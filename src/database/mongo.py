import json  # Added import for json
from pymongo import MongoClient
from bson import ObjectId
from datetime import datetime
import uuid
from dotenv import load_dotenv
import os

path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
load_dotenv(os.path.join(path, ".env"))


class MongoDatabase:
    def __init__(self):
        connection_string = os.getenv("MONGO_CONNECTION_STRING")
        self.client = MongoClient(connection_string)
        self.db = self.client[os.getenv("MONGO_DB_NAME")]

    def handle_conversation(
        self,
        session_id,
        message,
        role,
        channel,
        user_id=None,
        function_call=None,
        user=None,
    ):
        existing_doc = self.db.conversations.find_one({"sessionId": session_id})

        if existing_doc:
            conversation_id = existing_doc["_id"]
        else:
            new_conversation = {
                "sessionId": session_id,
                "channel": channel,
                "isRead": False,
                "isBotActive": True,
                "createdAt": datetime.utcnow(),
                "updatedAt": datetime.utcnow(),
                "user": (
                    user
                    if user
                    else {
                        "first_name": "Visitor",
                        "last_name": session_id[-4:],
                        "profile_url": None,
                        "id": user_id if user_id else str(uuid.uuid4()),
                    }
                ),
            }

            result = self.db.conversations.insert_one(new_conversation)
            conversation_id = result.inserted_id

        # Create the new message with a predefined ObjectId
        message_id = str(uuid.uuid4())
        message_doc = {
            "_id": ObjectId(),
            "messageId": message_id,
            "conversationId": conversation_id,
            "role": role,
            "message": message,
            "timestamp": datetime.utcnow(),
            "isRead": False,
            "isEcho": False,
        }

        if function_call:
            message_doc["function_call"] = function_call

        # Insert the message into the messages collection
        self.db.messages.insert_one(message_doc)

        # Update the conversation document with the latest messageData
        self.db.conversations.update_one(
            {"_id": conversation_id},
            {"$set": {"messageData": message_doc}},
            upsert=True,
        )

    def get_conversation_messages(self, session_id):
        conversation = self.db.conversations.find_one({"sessionId": session_id})
        if not conversation:
            return []

        conversation_id = conversation["_id"]

        messages = self.db.messages.find(
            {"conversationId": conversation_id},
            {"_id": 0, "role": 1, "message": 1, "timestamp": 1},
        ).sort("timestamp", 1)

        return list(messages)

    def create_message(self, session_id, message, role):
        conversation = self.db.conversations.find_one({"sessionId": session_id})
        if not conversation:
            raise ValueError(f"No conversation found with sessionId: {session_id}")

        new_message = {
            "_id": ObjectId(),
            "messageId": str(uuid.uuid4()),
            "conversationId": conversation["_id"],
            "role": role,
            "message": message,
            "timestamp": datetime.utcnow(),
            "isRead": False,
            "isEcho": False,
        }

        # Insert the message into the messages collection
        self.db.messages.insert_one(new_message)

        # Update the conversation document with the latest messageData
        self.db.conversations.update_one(
            {"_id": conversation["_id"]},
            {"$set": {"messageData": new_message}},
            upsert=True,
        )

        return new_message["_id"]

    def log_error(self, session_id: str, user_input: str, error_message: str):
        log_document = {
            "session_id": session_id,
            "user_input": user_input,
            "error_message": error_message,
            "timestamp": datetime.utcnow(),
        }
        self.db.logs.insert_one(log_document)

    def create_video_topic_document(
        self,
        relevant_topic: list[str],
        video_topic: str,
        subject: str,
        chapter: str,
        video_id: str,
    ):
        video_topic_document = {
            "relevant_topic": relevant_topic,  # relevant_topic is now a list
            "video_topic": video_topic,
            "subject": subject,
            "chapter": chapter,
            "video_id": video_id,
            "createdAt": datetime.utcnow(),
        }
        result = self.db.VideoTopic.insert_one(video_topic_document)
        return result.inserted_id

    def get_all_video_topics(self):
        """
        Retrieves specified fields from all documents in the VideoTopic collection.
        """
        projection = {
            "_id": 0,  # Exclude the document ID
            "video_topic": 1,  # Renamed from video_title as per existing schema
            "subject": 1,
            "chapter": 1,
            "relevant_topic": 1,
        }
        documents = self.db.VideoTopic.find({}, projection)
        return list(documents)

    def close_connection(self):
        self.client.close()

    def create_sample_weightage_data_from_json(
        self, json_file_path="src/database/factor.json"
    ):
        """
        Reads a JSON file and creates a document for each object in the
        "sampleWeightageData" collection.
        """
        try:
            with open(json_file_path, "r") as f:
                data = json.load(f)

            if not isinstance(data, list):
                print("Error: JSON data is not a list of objects.")
                return None

            collection = self.db["sampleWeightageData"]
            inserted_ids = []
            for record in data:
                # Add createdAt timestamp
                record_to_insert = (
                    record.copy()
                )  # Avoid modifying original data from json file
                record_to_insert["createdAt"] = datetime.utcnow()
                result = collection.insert_one(record_to_insert)
                inserted_ids.append(result.inserted_id)

            print(
                f"Successfully inserted {len(inserted_ids)} documents into sampleWeightageData."
            )
            return inserted_ids
        except FileNotFoundError:
            print(f"Error: The file {json_file_path} was not found.")
            return None
        except json.JSONDecodeError:
            print(f"Error: Could not decode JSON from the file {json_file_path}.")
            return None
        except Exception as e:
            print(f"An unexpected error occurred: {e}")
            return None

    def get_all_sample_weightage_data(self, exam_name: str = "CLAT"):
        """
        Retrieves all documents from the specified collection based on exam_name,
        excluding _id, topicId, and createdAt fields.
        """
        try:
            if exam_name == "CLAT":
                collection_name = "avgCLATquestionDifficulty2"
            elif exam_name == "IPMAT":
                collection_name = "avgIPMATquestionDifficulty"
            else:
                # Default to a fallback or raise an error
                collection_name = "avgCLATquestionDifficulty2"

            collection = self.db[collection_name]
            # Projection to exclude specific fields
            projection = {"_id": 0, "topicId": 0, "createdAt": 0}
            documents = collection.find({}, projection)
            return list(documents)
        except Exception as e:
            print(
                f"An unexpected error occurred while fetching sample weightage data for exam {exam_name}: {e}"
            )
            return []

    def upsert_question_assessment(
        self,
        question_id,
        question_name,
        difficulty_factor,
        qualitative_assessment,
        factor_scores,
        estimated_time_factor_score,
        topicsName,
        topicsId,
        sub_question_id=None,
        trickiness_of_choices=None,
        testId=None,
        year=None,
    ):
        collection = self.db["IPMATquestionDifficultyV2"]
        now = datetime.utcnow()

        topics = []
        for topic_id, topic_name in zip(topicsId, topicsName):
            topics.append({"id": topic_id, "name": topic_name})

        assessment_data = {
            "difficulty_factor": difficulty_factor,
            "qualitative_assessment": qualitative_assessment,
            "factor_scores": factor_scores,
            "estimated_time_factor_score": estimated_time_factor_score,
            "topics": topics,
            "updatedAt": now,
        }
        if trickiness_of_choices:
            assessment_data["trickiness_of_choices"] = trickiness_of_choices

        if sub_question_id is not None:
            assessment_data["sub_question_id"] = sub_question_id

        existing_question_doc = collection.find_one({"question_id": question_id})

        if existing_question_doc:
            if sub_question_id is not None:
                # Update or add sub-question
                sub_questions = existing_question_doc.get("sub_questions", [])
                sub_question_index = next(
                    (
                        i
                        for i, sub in enumerate(sub_questions)
                        if sub["sub_question_id"] == sub_question_id
                    ),
                    None,
                )

                if sub_question_index is not None:
                    collection.update_one(
                        {"question_id": question_id},
                        {
                            "$set": {
                                f"sub_questions.{sub_question_index}": assessment_data,
                                "updatedAt": now,
                            }
                        },
                    )
                else:
                    collection.update_one(
                        {"question_id": question_id},
                        {
                            "$push": {"sub_questions": assessment_data},
                            "$set": {"updatedAt": now},
                        },
                    )
            else:
                # Update top-level assessment for simple questions
                collection.update_one(
                    {"question_id": question_id}, {"$set": assessment_data}
                )
        else:
            # Create new document
            new_question_doc = {
                "question_id": question_id,
                "question_name": question_name,
                "testId": testId,
                "year": year,
                "createdAt": now,
                "updatedAt": now,
            }
            if sub_question_id is not None:
                new_question_doc["sub_questions"] = [assessment_data]
            else:
                new_question_doc.update(assessment_data)

            collection.insert_one(new_question_doc)

    def create_conversation(self, conversationId, userId, role, message):
        conversations_collection = self.db["Conversations"]
        messages_collection = self.db["Messages"]
        now = datetime.utcnow()

        # Check if a conversation with the given conversationId already exists
        existing_conversation = conversations_collection.find_one(
            {"conversationId": conversationId}
        )

        if not existing_conversation:
            # Create a new conversation
            new_conversation = {
                "userId": userId,
                "conversationId": conversationId,
                "createdAt": now,
                "updatedAt": now,
                "name": message,  # First message
            }
            conversations_collection.insert_one(new_conversation)
        else:
            # Update the existing conversation's updatedAt timestamp
            conversations_collection.update_one(
                {"conversationId": conversationId}, {"$set": {"updatedAt": now}}
            )

        # Create a new message in the "Messages" collection
        new_message = {
            "userId": userId,
            "conversationId": conversationId,
            "role": role,
            "message": message,
            "createdAt": now,
        }
        messages_collection.insert_one(new_message)

    def get_messages_by_conversation_id(self, conversationId):
        messages_collection = self.db["Messages"]
        messages_cursor = messages_collection.find({"conversationId": conversationId})
        result = []
        for message in messages_cursor:
            message["_id"] = str(message["_id"])
            # Convert datetime to string if it exists
            if "createdAt" in message and isinstance(message["createdAt"], datetime):
                message["createdAt"] = message["createdAt"].isoformat()
            result.append(message)
        return result

    def get_conversations_by_user_id(self, userId: str):
        """
        Retrieves all conversation documents for a given userId.
        """
        try:
            conversations_collection = self.db["Conversations"]
            conversations_cursor = conversations_collection.find(
                {"userId": int(userId)}
            )
            result = []
            for conversation in conversations_cursor:
                conversation["_id"] = str(conversation["_id"])
                # Convert datetime objects to strings
                if "createdAt" in conversation and isinstance(
                    conversation["createdAt"], datetime
                ):
                    conversation["createdAt"] = conversation["createdAt"].isoformat()
                if "updatedAt" in conversation and isinstance(
                    conversation["updatedAt"], datetime
                ):
                    conversation["updatedAt"] = conversation["updatedAt"].isoformat()
                result.append(conversation)
            return result
        except Exception as e:
            print(
                f"An unexpected error occurred while fetching conversations for user {userId}: {e}"
            )
            return []

    def convert_year_to_number(self):
        collection = self.db["IPMATquestionDifficultyV2"]
        documents_to_update = collection.find({"year": {"$type": "string"}})

        updated_count = 0
        for doc in documents_to_update:
            try:
                numeric_year = int(doc["year"])
                collection.update_one(
                    {"_id": doc["_id"]}, {"$set": {"year": numeric_year}}
                )
                updated_count += 1
            except (ValueError, TypeError):
                print(
                    f"Could not convert year to number for document with _id: {doc['_id']}"
                )

        return {
            "status": "success",
            "message": f"Successfully updated {updated_count} documents.",
        }

    def calculate_avg_difficulty(self):
        collection = self.db["IPMATquestionDifficultyV2"]
        pipeline = [
            {
                "$project": {
                    "year": "$year",
                    "items": {
                        "$ifNull": [
                            "$sub_questions",
                            [
                                {
                                    "difficulty_factor": "$difficulty_factor",
                                    "topics": "$topics",
                                }
                            ],
                        ]
                    },
                }
            },
            {"$unwind": "$items"},
            {"$unwind": "$items.topics"},
            {
                "$group": {
                    "_id": {
                        "topicId": "$items.topics.id",
                        "topicName": "$items.topics.name",
                        "year": "$year",
                    },
                    "total_difficulty": {"$sum": "$items.difficulty_factor"},
                    "no_of_questions": {"$sum": 1},
                }
            },
            {
                "$group": {
                    "_id": {"topicId": "$_id.topicId", "topicName": "$_id.topicName"},
                    "yearly_data": {
                        "$push": {"year": "$_id.year", "count": "$no_of_questions"}
                    },
                    "total_difficulty": {"$sum": "$total_difficulty"},
                    "total_questions": {"$sum": "$no_of_questions"},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "topicId": "$_id.topicId",
                    "topicName": "$_id.topicName",
                    "avg_difficulty_factor": {
                        "$divide": ["$total_difficulty", "$total_questions"]
                    },
                    "no_of_questions": "$total_questions",
                    "questions_per_year": "$yearly_data",
                }
            },
        ]
        results = list(collection.aggregate(pipeline))

        for result in results:
            avg_difficulty = result["avg_difficulty_factor"]
            if avg_difficulty >= 17.9:
                result["Difficulty_lavel"] = "Hard"
            elif 12.0 <= avg_difficulty < 17.9:
                result["Difficulty_lavel"] = "Medium"
            elif 0 < avg_difficulty < 12.0:
                result["Difficulty_lavel"] = "Easy"
            else:
                result["Difficulty_lavel"] = "Undefined"

            result["createdAt"] = datetime.utcnow()

            self.db.avgIPMATquestionDifficulty.update_one(
                {"topicId": result["topicId"]}, {"$set": result}, upsert=True
            )

        return {
            "status": "success",
            "message": f"Successfully updated average difficulty for {len(results)} topics.",
        }

    def get_all_avg_clat_question_difficulty(self):
        """
        Retrieves all documents from the "avgCLATquestionDifficulty" collection.
        """
        try:
            collection = self.db["avgCLATquestionDifficulty"]
            documents = collection.find({})
            return list(documents)
        except Exception as e:
            print(
                f"An unexpected error occurred while fetching avgCLATquestionDifficulty data: {e}"
            )
            return []

    def update_avg_clat_question_difficulty(self, doc_id, updated_data):
        """
        Updates a document in the avgCLATquestionDifficulty collection.
        """
        try:
            collection = self.db["avgCLATquestionDifficulty"]
            collection.update_one({"_id": doc_id}, {"$set": updated_data})
        except Exception as e:
            print(
                f"An unexpected error occurred while updating avgCLATquestionDifficulty data: {e}"
            )

    def get_all_avg_ipmat_question_difficulty(self):
        """
        Retrieves all documents from the "avgIPMATquestionDifficulty" collection.
        """
        try:
            collection = self.db["avgIPMATquestionDifficulty"]
            documents = collection.find({})
            return list(documents)
        except Exception as e:
            print(
                f"An unexpected error occurred while fetching avgIPMATquestionDifficulty data: {e}"
            )
            return []

    def update_avg_ipmat_question_difficulty(self, doc_id, updated_data):
        """
        Updates a document in the avgIPMATquestionDifficulty collection.
        """
        try:
            collection = self.db["avgIPMATquestionDifficulty"]
            collection.update_one({"_id": doc_id}, {"$set": updated_data})
        except Exception as e:
            print(
                f"An unexpected error occurred while updating avgIPMATquestionDifficulty data: {e}"
            )

    def calculate_and_update_weightage(self):
        """
        Calculates and updates the 'Weightage' for each document in the
        'avgCLATquestionDifficulty' collection based on 'Adjusted_Difficulty_lavel'
        and 'no_of_questions'.
        """
        collection = self.db["avgCLATquestionDifficulty"]
        documents_to_update = list(
            collection.find(
                {"Adjusted_Difficulty_lavel": {"$in": ["Easy", "Medium", "Hard"]}}
            )
        )

        if not documents_to_update:
            return {"status": "success", "message": "No documents to update."}

        difficulty_map = {
            "Easy": {"factor": 2, "risk": 0.9},
            "Medium": {"factor": 1.5, "risk": 0.8},
            "Hard": {"factor": 1, "risk": 0.7},
        }

        updated_count = 0
        for doc in documents_to_update:
            difficulty_level = doc.get("Adjusted_Difficulty_lavel")
            no_of_questions = doc.get("no_of_questions")

            if difficulty_level in difficulty_map and no_of_questions is not None:
                factors = difficulty_map[difficulty_level]
                weightage = no_of_questions * factors["factor"] * factors["risk"]

                result = collection.update_one(
                    {"_id": doc["_id"]}, {"$set": {"Weightage": weightage}}
                )
                if result.modified_count > 0:
                    updated_count += 1

        return {
            "status": "success",
            "message": f"Successfully updated Weightage for {updated_count} documents.",
        }

    def calculate_ipmat_weightage(self):
        """
        Calculates and updates the 'Weightage' for each document in the
        'avgIPMATquestionDifficulty' collection based on a set of rules.
        This handles cases where a topic has questions in years with and without
        negative marking.
        """
        collection = self.db["avgIPMATquestionDifficulty"]
        documents = list(collection.find({}))

        # Define the factors and marks as per the rules
        difficulty_factors = {"Easy": 2, "Medium": 1.5, "Hard": 1}
        # Risk Adjustment Factor for exams with negative marking (e.g., 2024)
        risk_adjustment_factors = {"Easy": 0.9, "Medium": 0.8, "Hard": 0.7}
        # Hardness Penalty Factor for exams without negative marking
        hardness_penalty_factors = {"Easy": 1.0, "Medium": 1.0, "Hard": 0.8}
        marks_per_question = 4

        updated_count = 0
        for doc in documents:
            total_weightage = 0
            # Use 'Adjusted_Difficulty_lavel' for calculation
            difficulty_level = doc.get("Adjusted_Difficulty_lavel")

            # Skip documents without a valid difficulty level
            if not difficulty_level or difficulty_level not in difficulty_factors:
                continue

            # Get the factors for the specific difficulty level
            difficulty_factor = difficulty_factors[difficulty_level]
            risk_adjustment_factor = risk_adjustment_factors[difficulty_level]
            hardness_penalty_factor = hardness_penalty_factors[difficulty_level]

            questions_per_year = doc.get("questions_per_year", [])

            # Iterate over each year's question data for the topic
            for year_data in questions_per_year:
                year = year_data.get("year")
                count = year_data.get("count")

                if year is None or count is None:
                    continue

                # Apply the appropriate weightage formula based on the year
                if year == 2024:
                    # Case 1: Exam with Negative Marking (Year 2024)
                    # Formula: Count * Marks * Difficulty * Risk Adjustment
                    weight_for_year = (
                        count
                        * marks_per_question
                        * difficulty_factor
                        * risk_adjustment_factor
                    )
                else:
                    # Case 2: Exam without Negative Marking (Other Years)
                    # Formula: Count * Marks * Difficulty * Hardness Penalty
                    weight_for_year = (
                        count
                        * marks_per_question
                        * difficulty_factor
                        * hardness_penalty_factor
                    )

                # Add the calculated weightage for the year to the total
                total_weightage += weight_for_year

            # Update the document in the database with the calculated weightage
            result = collection.update_one(
                {"_id": doc["_id"]}, {"$set": {"Weightage": total_weightage}}
            )
            if result.modified_count > 0:
                updated_count += 1

        return {
            "status": "success",
            "message": f"Successfully updated Weightage for {updated_count} documents.",
        }

    def create_distress_message(self, userId, message, conversationId, summary=None):
        distress_collection = self.db["distressMessages"]
        now = datetime.utcnow()

        distress_message = {
            "userId": userId,
            "message": message,
            "conversationId": conversationId,
            "createdAt": now,
        }
        if summary:
            distress_message["summary"] = summary

        distress_collection.insert_one(distress_message)


mongo_db = MongoDatabase()


def handle_conversation(
    session_id,
    message,
    role,
    channel,
    user_id=None,
    function_call=None,
    user=None,
):
    mongo_db.handle_conversation(
        session_id, message, role, channel, user_id, function_call, user
    )


def get_conversation_messages(session_id):
    return mongo_db.get_conversation_messages(session_id)


def create_message(session_id, message, role):
    return mongo_db.create_message(session_id, message, role)


def log_error(session_id: str, user_input: str, error_message: str):
    mongo_db.log_error(session_id, user_input, error_message)


def create_video_topic_document(
    relevant_topic: list[str],
    video_topic: str,
    subject: str,
    chapter: str,
    video_id: str,
):
    return mongo_db.create_video_topic_document(
        relevant_topic, video_topic, subject, chapter, video_id
    )


def get_all_video_topics():
    return mongo_db.get_all_video_topics()


def create_sample_weightage_data_from_json(json_file_path="src/database/factor.json"):
    return mongo_db.create_sample_weightage_data_from_json(json_file_path)


def get_all_sample_weightage_data(exam_name: str = "CLAT"):
    return mongo_db.get_all_sample_weightage_data(exam_name)


def upsert_question_assessment(
    question_id,
    question_name,
    difficulty_factor,
    qualitative_assessment,
    factor_scores,
    estimated_time_factor_score,
    topicsName,
    topicsId,
    sub_question_id=None,
    trickiness_of_choices=None,
    testId=None,
    year=None,
):
    return mongo_db.upsert_question_assessment(
        question_id,
        question_name,
        difficulty_factor,
        qualitative_assessment,
        factor_scores,
        estimated_time_factor_score,
        topicsName,
        topicsId,
        sub_question_id,
        trickiness_of_choices,
        testId,
        year,
    )


def create_conversation(conversationId, userId, role, message):
    return mongo_db.create_conversation(conversationId, userId, role, message)


def get_messages_by_conversation_id(conversationId):
    return mongo_db.get_messages_by_conversation_id(conversationId)


def get_conversations_by_user_id(userId: str):
    return mongo_db.get_conversations_by_user_id(userId)


def convert_year_to_number():
    return mongo_db.convert_year_to_number()


def calculate_avg_difficulty():
    return mongo_db.calculate_avg_difficulty()


def get_all_avg_clat_question_difficulty():
    return mongo_db.get_all_avg_clat_question_difficulty()


def update_avg_clat_question_difficulty(doc_id, updated_data):
    return mongo_db.update_avg_clat_question_difficulty(doc_id, updated_data)


def get_all_avg_ipmat_question_difficulty():
    return mongo_db.get_all_avg_ipmat_question_difficulty()


def update_avg_ipmat_question_difficulty(doc_id, updated_data):
    return mongo_db.update_avg_ipmat_question_difficulty(doc_id, updated_data)


def calculate_and_update_weightage():
    return mongo_db.calculate_and_update_weightage()


def calculate_ipmat_weightage():
    return mongo_db.calculate_ipmat_weightage()


def create_distress_message(userId, message, conversationId, summary=None):
    return mongo_db.create_distress_message(userId, message, conversationId, summary)


# upsert_question_details(
#     question_id="Q123",
#     question_name="Sample Question",
#     sub_question_id="SQ1",
#     difficulty_factor=0.5,
#     qualitative_assessment={"clarity": 4, "relevance": 5},
#     factor_scores={"conceptual": 3, "analytical": 4},
#     estimated_time_factor_score=2.5,
#     topicsName=["Math", "Algebra"],
#     topicsId=["T1", "T2"]
# )
