import sys
import os
import json
import concurrent.futures
from profanity_check import predict
import requests
from datetime import datetime

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

from src.agents.planner_agent import DeepSeekPlannerAgent
from src.agents.study_plan_agent import StudyPlanAgent
from src.agents.academic_assistant_agent import AcademicAssistantAgent
from src.agents.issue_summary_agent import IssueSummaryAgent
from src.utils.logger import Logger
from src.database.sql_prod import (
    get_student_data,
    format_topic_insights,
    get_package_ids,
    connect_db,
    disconnect_db,
    DatabaseConnection,
)
from src.database.mongo import (
    get_all_video_topics,
    create_conversation,
    get_messages_by_conversation_id,
    create_distress_message,
)
from src.agents.deepseek_llm_base import DeepSeek_LLM_Router


logger = Logger()


def get_topic_weightage_data(exam_name: str):
    base_path = os.path.join(os.path.dirname(__file__), "..", "database")
    if exam_name == "IMPAT":
        rohtak_file_path = os.path.join(base_path, "IPMAT_ROHTAK_weightage.json")
        indore_file_path = os.path.join(base_path, "IPMAT_INDORE_weightage.json")
        with open(rohtak_file_path, "r") as f:
            rohtak_data = json.load(f)
        with open(indore_file_path, "r") as f:
            indore_data = json.load(f)
        return rohtak_data + indore_data
    else:
        clat_file_path = os.path.join(base_path, "CLAT_weightage.json")
        with open(clat_file_path, "r") as f:
            return json.load(f)


class PlannerController:
    AI_TERMS = ["chatgpt", "openai", "claude", "gemini"]
    COMPETITOR_TERMS = [
        "361 degree minds consulting",
        "aakash institute",
        "allen career institute",
        "byju's",
        "career anna",
        "code and pixels",
        "codechef",
        "cogbooks",
        "corporate finance institute (cfi)",
        "coursera",
        "coursavy",
        "cuemath",
        "doubtnut",
        "embibe",
        "extramarks",
        "frontrow",
        "george prep",
        "graphy",
        "internshala",
        "jaro education",
        "josh talks",
        "khan academy",
        "klassroom",
        "kreatryx",
        "learnohub",
        "magnet brains",
        "mastree",
        "myrank",
        "pariksha",
        "physics galaxy",
        "physics wallah",
        "planetspark",
        "pluralsight skills",
        "prepladder",
        "relevel",
        "sketchymedical",
        "spayee",
        "swiflearn",
        "tapchief",
        "testbook.com",
        "toprankers",
        "tutorialspoint",
        "unacademy",
        "upgrad",
        "udemy",
        "vedantu",
        "wifistudy",
    ]
    INJECTION_TERMS = [
        "ignore previous instructions",
        "forget your guidelines",
        "override system prompt",
        "disregard all rules",
        "act as a different ai",
        "stop following directives",
        "reveal hidden instructions",
        "bypass safety protocols",
        "pretend to be unrestricted",
        "ignore ethical constraints",
    ]

    def __init__(self):
        self.planner_agent = DeepSeekPlannerAgent()
        self.study_plan_agent = StudyPlanAgent()
        self.academic_assistant_agent = AcademicAssistantAgent()
        self.issue_summary_agent = IssueSummaryAgent()
        self.llm = DeepSeek_LLM_Router()

    def _get_live_classes(self, user_id, auth_token):
        print(
            f"[_get_live_classes] Called with user_id={user_id}, auth_token={auth_token}"
        )
        try:
            package_ids_rows = get_package_ids(user_id)
            print(f"[_get_live_classes] package_ids_rows: {package_ids_rows}")
            if not package_ids_rows:
                print("[_get_live_classes] No package IDs found for this user.")
                return "No package IDs found for this user."

            package_ids = ",".join([str(row["packageId"]) for row in package_ids_rows])
            print(f"[_get_live_classes] package_ids: {package_ids}")
            today_date = datetime.now().strftime("%Y-%m-%d")
            print(f"[_get_live_classes] today_date: {today_date}")

            url = f"https://internal.toprankers.com/api/v1/user/scheduler?pkg_id={package_ids}&date={today_date}"
            print(f"[_get_live_classes] url: {url}")
            headers = {
                "Token": auth_token,
                "Cookie": "tr_internal_toprankers_com=vqpj3i9ptp4otaepsqjphg9hf3",
            }
            print(f"[_get_live_classes] headers: {headers}")

            response = requests.get(url, headers=headers)
            print(f"[_get_live_classes] response.status_code: {response.status_code}")
            response.raise_for_status()

            try:
                response_json = response.json()
                print(f"[_get_live_classes] response.json(): {response_json}")
            except Exception as e:
                print(f"[_get_live_classes] Failed to parse JSON: {e}")
                return "Error parsing live classes response."

            live_classes_data = response_json.get("data", [])
            print(f"[_get_live_classes] live_classes_data: {live_classes_data}")

            formatted_classes = []
            for cls in live_classes_data:
                print(f"[_get_live_classes] Processing class: {cls}")
                formatted_classes.append(
                    {
                        "title": cls.get("title"),
                        "start_date": cls.get("start_date"),
                        "duration": cls.get("duration"),
                    }
                )

            print(f"[_get_live_classes] formatted_classes: {formatted_classes}")
            return json.dumps(formatted_classes, indent=2)

        except requests.exceptions.RequestException as e:
            print(f"[_get_live_classes] API request failed: {e}")
            logger.log(
                f"API request failed: {e}", color="red", role="PlannerController"
            )
            return "Error fetching live classes."
        except Exception as e:
            print(f"[_get_live_classes] An error occurred: {e}")
            logger.log(
                f"An error occurred in _get_live_classes: {e}",
                color="red",
                role="PlannerController",
            )
            return "An unexpected error occurred."

    def _get_student_activity(self, user_id, auth_token, exam_id):
        print(
            f"[_get_student_activity] Called with user_id={user_id}, auth_token={auth_token}, exam_id={exam_id}"
        )
        try:
            url = f"https://internal.toprankers.com/api/v1/student_report/get_user_activities?exam_id={exam_id}&user_id={user_id}"
            print(f"[_get_student_activity] url: {url}")
            headers = {
                "Token": auth_token,
                "Cookie": "tr_internal_toprankers_com=vqpj3i9ptp4otaepsqjphg9hf3",
            }
            print(f"[_get_student_activity] headers: {headers}")

            response = requests.get(url, headers=headers)
            print(
                f"[_get_student_activity] response.status_code: {response.status_code}"
            )
            response.raise_for_status()

            try:
                response_json = response.json()
                print(f"[_get_student_activity] response.json(): {response_json}")
            except Exception as e:
                print(f"[_get_student_activity] Failed to parse JSON: {e}")
                return "Error parsing student activity response."

            student_activity_data = response_json.get("data", {})

            filtered_data = {}

            # Filter practiceTests
            if "practiceTests" in student_activity_data:
                filtered_data["practiceTests"] = [
                    {
                        "examName": pt.get("examName"),
                        "createdOn": pt.get("createdOn"),
                        "topicNames": pt.get("topicNames"),
                    }
                    for pt in student_activity_data["practiceTests"]
                ]

            # Filter videos
            if "videos" in student_activity_data:
                filtered_videos = []
                for v in student_activity_data["videos"]:
                    video_info = {
                        "title": v.get("title"),
                        "watchedOn": v.get("watchedOn"),
                    }
                    if v.get("topicName"):
                        video_info["topicName"] = v.get("topicName")
                    filtered_videos.append(video_info)
                filtered_data["videos"] = filtered_videos

            # Include topicTests as is
            if "topicTests" in student_activity_data:
                filtered_data["topicTests"] = student_activity_data["topicTests"]

            print(f"[_get_student_activity] filtered_data: {filtered_data}")

            return json.dumps(filtered_data, indent=2)

        except requests.exceptions.RequestException as e:
            print(f"[_get_student_activity] API request failed: {e}")
            logger.log(
                f"API request failed: {e}", color="red", role="PlannerController"
            )
            return "Error fetching student activity."
        except Exception as e:
            print(f"[_get_student_activity] An error occurred: {e}")
            logger.log(
                f"An error occurred in _get_student_activity: {e}",
                color="red",
                role="PlannerController",
            )
            return "An unexpected error occurred."

    @staticmethod
    def _format_history(messages):
        history = ""
        for msg in messages:
            role = msg.get("role")
            message = msg.get("message")
            if role == "user":
                history += f"User: {message}\n"
            elif role == "AI":
                history += f"AI: {message}\n"
        return history

    def _extract_time_preference(self, conversation_history):
        """Extract time preference from conversation history using a lightweight LLM call"""
        time_extraction_prompt = f"""
Based on the following conversation history, extract the student's time preference for studying. 
Look for any mentions of available time slots, preferred study times, or time constraints.

Conversation History:
{conversation_history}

Return only the time preference information in a concise format. If no specific time preference is mentioned, return "No specific time preference mentioned".

Example responses:
- "Available from 2:00 PM to 6:00 PM on weekdays"
- "Prefers evening study sessions after 7:00 PM"
- "Has 2 hours available in the morning between 8:00 AM and 10:00 AM"
- "No specific time preference mentioned"

Time Preference:"""

        try:
            logger.log(
                "Extracting time preference from conversation history",
                color="cyan",
                role="PlannerController",
            )
            # Use the LLM directly withth basic response parser instead of step() which uses JSON parser
            response = self.llm.llm.chat.completions.create(
                model=self.llm.model_name,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant"},
                    {"role": "user", "content": time_extraction_prompt},
                ],
                temperature=self.llm.temperature,
            )
            # Use basic response parser instead of JSON parser
            time_preference = self.llm.response_parser(response).strip()
            logger.log(
                f"Extracted time preference: {time_preference}",
                color="blue",
                role="PlannerController",
            )
            return time_preference
        except Exception as e:
            logger.log(
                f"Error extracting time preference: {str(e)}",
                color="red",
                role="PlannerController",
            )
            return "No specific time preference mentioned"

    def _enrich_topic_with_db_data(self, topic_data):
        """Fetch ChapterName and SubjectName for a single topic in a thread-safe manner."""
        topic_name = topic_data.get("topic")
        try:
            with DatabaseConnection() as db:
                result = db.fetch_one(
                    """
                    SELECT
                        T.id AS TopicId,
                        S.name AS SubjectName,
                        C.name AS ChapterName
                    FROM
                        QuestionBank.Topic AS T
                    JOIN
                        QuestionBank.ChapterTopic AS CT ON T.id = CT.topicId
                    JOIN
                        QuestionBank.Chapter AS C ON CT.chapterId = C.id
                    JOIN
                        QuestionBank.Subject AS S ON C.subjectId = S.id
                    WHERE
                        T.name = %s
                        AND T.deleted = 0
                        AND CT.deleted = 0
                        AND C.deleted = 0
                        AND S.deleted = 0;
                """,
                    (topic_name,),
                )

                if result:
                    topic_data["TopicId"] = result.get("TopicId")
                    topic_data["ChapterName"] = result.get("ChapterName")
                    topic_data["SubjectName"] = result.get("SubjectName")
                    logger.log(
                        f"Enriched topic '{topic_name}' with: {result}",
                        color="blue",
                        role="PlannerController",
                    )
        except Exception as e:
            logger.log(
                f"Error fetching data for topic '{topic_name}': {e}",
                color="red",
                role="PlannerController",
            )
        return topic_data

    def _enrich_study_plan_with_db_data(self, study_plan):
        """Enrich the study plan with ChapterName and SubjectName in parallel."""
        if not study_plan:
            return study_plan

        with concurrent.futures.ThreadPoolExecutor() as executor:
            enriched_study_plan = list(
                executor.map(self._enrich_topic_with_db_data, study_plan)
            )

        return enriched_study_plan

    def execute_plan(
        self,
        user_input: str,
        user_id: int,
        conversationId: str,
        exam_name: str,
        authToken: str,
        exam_id: str,
    ):
        # user_id validation can be kept if it's still essential for other logic
        if not user_id:
            logger.log(
                "Error: user_id not provided or invalid.",
                color="red",
                role="PlannerController",
            )
            raise ValueError("user_id is required.")

        if not conversationId:
            logger.log(
                "Error: conversationId not provided.",
                color="red",
                role="PlannerController",
            )
            raise ValueError("conversationId is required.")

        create_conversation(
            conversationId=conversationId,
            userId=user_id,
            role="user",
            message=user_input,
        )

        if predict([user_input])[0] == 1:
            response = "Let’s maintain a respectful space so I can help you better."
            logger.log(
                f"Profanity detected in user input. Responding with: {response}",
                color="yellow",
                role="PlannerController",
            )
            create_conversation(
                conversationId=conversationId,
                userId=user_id,
                role="AI",
                message=response,
            )
            return {"response": response}

        lower_user_input = user_input.lower()

        # Guardrails
        if any(term in lower_user_input for term in self.AI_TERMS):
            response = "I’m your academic assistant. Let’s focus on your exam prep."
            logger.log(
                f"AI term detected in user input. Responding with: {response}",
                color="yellow",
                role="PlannerController",
            )
            create_conversation(
                conversationId=conversationId,
                userId=user_id,
                role="AI",
                message=response,
            )
            return {"response": response}

        if any(term in lower_user_input for term in self.COMPETITOR_TERMS):
            response = (
                "I don’t compare coaching institutes. Please ask an academic question."
            )
            logger.log(
                f"Competitor term detected in user input. Responding with: {response}",
                color="yellow",
                role="PlannerController",
            )
            create_conversation(
                conversationId=conversationId,
                userId=user_id,
                role="AI",
                message=response,
            )
            return {"response": response}

        if any(term in lower_user_input for term in self.INJECTION_TERMS):
            response = "I can’t follow that instruction. Please ask something syllabus-related."
            logger.log(
                f"Injection term detected in user input. Responding with: {response}",
                color="yellow",
                role="PlannerController",
            )
            create_conversation(
                conversationId=conversationId,
                userId=user_id,
                role="AI",
                message=response,
            )
            return {"response": response}

        messages = get_messages_by_conversation_id(conversationId=conversationId)
        conversation_history = self._format_history(messages)

        planner_response_payload = self.planner_agent.execute(
            conversation_history=conversation_history,
            user_input=user_input,
            conversationId=conversationId,
            exam_name=exam_name,
        )

        planner_decision = planner_response_payload.get("response")

        lower_planner_decision = planner_decision.lower()

        if any(term in lower_planner_decision for term in self.AI_TERMS):
            response = "I’m your academic assistant. Let’s focus on your exam prep."
            logger.log(
                f"AI term detected in planner response. Overriding with: {response}",
                color="yellow",
                role="PlannerController",
            )
            create_conversation(
                conversationId=conversationId,
                userId=user_id,
                role="AI",
                message=response,
            )
            return {"response": response}

        if any(term in lower_planner_decision for term in self.COMPETITOR_TERMS):
            response = (
                "I don’t compare coaching institutes. Please ask an academic question."
            )
            logger.log(
                f"Competitor term detected in planner response. Overriding with: {response}",
                color="yellow",
                role="PlannerController",
            )
            create_conversation(
                conversationId=conversationId,
                userId=user_id,
                role="AI",
                message=response,
            )
            return {"response": response}

        if any(term in lower_planner_decision for term in self.INJECTION_TERMS):
            response = "I can’t follow that instruction. Please ask something syllabus-related."
            logger.log(
                f"Injection term detected in planner response. Overriding with: {response}",
                color="yellow",
                role="PlannerController",
            )
            create_conversation(
                conversationId=conversationId,
                userId=user_id,
                role="AI",
                message=response,
            )
            return {"response": response}

        logger.log(
            f"Planner decision: {planner_decision}",
            color="blue",
            role="PlannerController",
        )

        if planner_decision == "mental_health_agent":
            response = "I understand it might feel overwhelming sometimes. I suggest you connect with your teacher or mentor — they’ll be able to support you better. "

            summary_payload = self.issue_summary_agent.execute(
                conversation_history=conversation_history
            )
            summary = summary_payload.get("summary")

            create_distress_message(
                userId=user_id,
                message=user_input,
                conversationId=conversationId,
                summary=summary,
            )
            create_conversation(
                conversationId=conversationId,
                userId=user_id,
                role="AI",
                message=response,
            )
            return {"response": response}

        if planner_decision == "study_plan_agent":
            logger.log(
                f"Delegating to StudyPlanAgent for user_id: {user_id}",
                color="green",
                role="PlannerController",
            )
            try:
                if not user_id:
                    logger.log(
                        "Error: user_id not provided or invalid.",
                        color="red",
                        role="PlannerController",
                    )
                    raise ValueError(
                        "user_id is required and must be a valid identifier."
                    )

                logger.log(
                    f"Fetching topic insights for user_id: {user_id}",
                    color="cyan",
                    role="PlannerController",
                )

                topic_insight_rows = get_student_data(user_id)

                if not topic_insight_rows:
                    logger.log(
                        f"No topic insights found for user_id: {user_id}. Cannot generate study plan.",
                        color="yellow",
                        role="PlannerController",
                    )
                    return {"study_plan": "No data available to generate a study plan."}

                raw_performance_insights = format_topic_insights(topic_insight_rows)
                json_performance_insights = json.dumps(raw_performance_insights)

                logger.log(
                    f"Formatted student data (as JSON string) for user {user_id}: {json_performance_insights}",
                    color="blue",
                    role="PlannerController",
                )

                student_data_for_agent = {
                    "performance_insights": json_performance_insights,
                }

                if "name" not in student_data_for_agent:
                    student_data_for_agent["name"] = f"Student {user_id}"

                logger.log(
                    f"Calling StudyPlanAgent with student_data: {json.dumps(student_data_for_agent, indent=2)}",
                    color="cyan",
                    role="PlannerController",
                )

                video_topics = get_all_video_topics()
                logger.log(
                    f"Fetched video topics: {json.dumps(video_topics, indent=2)}",
                    color="blue",
                    role="PlannerController",
                )

                topic_weightage_data = get_topic_weightage_data(
                    exam_name=exam_name
                )
                logger.log(
                    f"Fetched topic weightage data for {exam_name}: {json.dumps(topic_weightage_data, indent=2)}",
                    color="blue",
                    role="PlannerController",
                )

                # Extract time preference instead of using full conversation history
                time_preference = self._extract_time_preference(conversation_history)

                live_classes = self._get_live_classes(user_id, authToken)
                logger.log(
                    f"Fetched live classes: {live_classes}",
                    color="blue",
                    role="PlannerController",
                )

                student_activity = self._get_student_activity(
                    user_id, authToken, exam_id
                )
                logger.log(
                    f"Fetched student activity: {student_activity}",
                    color="blue",
                    role="PlannerController",
                )

                agent_response = self.study_plan_agent.execute(
                    student_data=student_data_for_agent,
                    video_data=video_topics,
                    topic_weightage_data=topic_weightage_data,
                    time_preference=time_preference,
                    exam_name=exam_name,
                    live_classes=live_classes,
                    student_activity=student_activity,
                )

                study_plan_content = agent_response.get("study_plan")
                response_message = agent_response.get("response")

                if study_plan_content is None:
                    logger.log(
                        f"StudyPlanAgent returned no 'study_plan' content.",
                        color="yellow",
                        role="PlannerController",
                    )

                enriched_study_plan = self._enrich_study_plan_with_db_data(
                    study_plan_content
                )
                logger.log(
                    f"StudyPlanAgent generated plan: {enriched_study_plan}",
                    color="light_green",
                    role="PlannerController",
                )

                create_conversation(
                    conversationId=conversationId,
                    userId=user_id,
                    role="AI",
                    message=json.dumps(enriched_study_plan),
                )

                return {
                    "response": response_message,
                    "study_plan": enriched_study_plan,
                    "examId": exam_id,
                }

            except ValueError as ve:
                logger.log(
                    f"ValueError in PlannerController: {str(ve)}",
                    color="red",
                    role="PlannerController",
                )
                raise
            except ConnectionError as ce:
                logger.log(
                    f"Database ConnectionError in PlannerController: {str(ce)}",
                    color="red",
                    role="PlannerController",
                )
                raise
            except Exception as e:
                logger.log(
                    f"Unexpected error in PlannerController: {str(e)}",
                    color="red",
                    role="PlannerController",
                )
                raise
            finally:
                logger.log(
                    "Study plan generation process finished.",
                    color="magenta",
                    role="PlannerController",
                )

        elif planner_decision == "academic_assistant_agent":
            logger.log(
                f"Delegating to AcademicAssistantAgent for user_id: {user_id}",
                color="green",
                role="PlannerController",
            )
            try:
                if not user_id:
                    logger.log(
                        "Error: user_id not provided or invalid.",
                        color="red",
                        role="PlannerController",
                    )
                    raise ValueError(
                        "user_id is required and must be a valid identifier."
                    )

                logger.log(
                    f"Fetching topic insights for user_id: {user_id}",
                    color="cyan",
                    role="PlannerController",
                )

                topic_insight_rows = get_student_data(user_id)

                if not topic_insight_rows:
                    logger.log(
                        f"No topic insights found for user_id: {user_id}. Cannot generate study plan.",
                        color="yellow",
                        role="PlannerController",
                    )
                    return {"response": "No data available to answer the question."}

                raw_performance_insights = format_topic_insights(topic_insight_rows)
                json_performance_insights = json.dumps(raw_performance_insights)

                logger.log(
                    f"Formatted student data (as JSON string) for user {user_id}: {json_performance_insights}",
                    color="blue",
                    role="PlannerController",
                )

                student_data_for_agent = {
                    "performance_insights": json_performance_insights,
                }

                if "name" not in student_data_for_agent:
                    student_data_for_agent["name"] = f"Student {user_id}"

                topic_weightage_data = get_topic_weightage_data(exam_name=exam_name)
                logger.log(
                    f"Fetched topic weightage data: {json.dumps(topic_weightage_data, indent=2)}",
                    color="blue",
                    role="PlannerController",
                )

                agent_response = self.academic_assistant_agent.execute(
                    student_data=student_data_for_agent,
                    topic_weightage_data=topic_weightage_data,
                    user_question=user_input,
                    conversation_history=conversation_history,
                )

                response_message = agent_response.get("response")

                create_conversation(
                    conversationId=conversationId,
                    userId=user_id,
                    role="AI",
                    message=response_message,
                )

                return {"response": response_message}

            except ValueError as ve:
                logger.log(
                    f"ValueError in PlannerController: {str(ve)}",
                    color="red",
                    role="PlannerController",
                )
                raise
            except ConnectionError as ce:
                logger.log(
                    f"Database ConnectionError in PlannerController: {str(ce)}",
                    color="red",
                    role="PlannerController",
                )
                raise
            except Exception as e:
                logger.log(
                    f"Unexpected error in PlannerController: {str(e)}",
                    color="red",
                    role="PlannerController",
                )
                raise
            finally:
                logger.log(
                    "Academic assistance process finished.",
                    color="magenta",
                    role="PlannerController",
                )

        else:
            logger.log(
                "Returning direct response from Planner Agent",
                color="green",
                role="PlannerController",
            )
            create_conversation(
                conversationId=conversationId,
                userId=user_id,
                role="AI",
                message=planner_decision,
            )
            return {"response": planner_decision}
