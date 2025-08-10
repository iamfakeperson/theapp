import mysql.connector
from mysql.connector import Error
import json
from dotenv import load_dotenv
import os

path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
load_dotenv(os.path.join(path, ".env"))

DB_HOST = os.getenv("DB_HOST")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DEFAULT_DB_NAME = os.getenv("DEFAULT_DB_NAME")


class DatabaseConnection:
    def __init__(self):
        self.host = DB_HOST
        self.user = DB_USER
        self.password = DB_PASSWORD
        self.database = DEFAULT_DB_NAME
        self.connection = None
        self.cursor = None
        self._connect()

    def _connect(self):
        if self.connection and self.connection.is_connected():
            return True
        try:
            self.connection = mysql.connector.connect(
                host=self.host,
                user=self.user,
                password=self.password,
                database=self.database,
            )
            if self.connection.is_connected():
                self.cursor = self.connection.cursor(dictionary=True, buffered=True)
                print(
                    f"Successfully connected to MySQL database: {self.database}"
                    if self.database
                    else "Successfully connected to MySQL server"
                )
                return True
        except Error as e:
            print(f"Error while connecting to MySQL: {e}")
            self.connection = None
            self.cursor = None
        return False

    def disconnect(self):
        if self.connection and self.connection.is_connected():
            if self.cursor:
                self.cursor.close()
            self.connection.close()
            print("MySQL connection is closed.")
        self.connection = None
        self.cursor = None

    def __enter__(self):
        if not self.connection or not self.connection.is_connected():
            self._connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()

    def execute_query(self, query, params=None):
        if not self.connection or not self.connection.is_connected() or not self.cursor:
            print("Not connected to database. Attempting to reconnect...")
            if not self._connect():
                print("Failed to reconnect to the database.")
                return None
        try:
            self.cursor.execute(query, params or ())
            print("Query executed successfully.")
            return self.cursor
        except Error as e:
            print(f"Error executing query: {e}")
            return None

    def fetch_one(self, query, params=None):
        cursor = self.execute_query(query, params)
        if cursor:
            return cursor.fetchone()
        return None

    def fetch_all(self, query, params=None):
        cursor = self.execute_query(query, params)
        if cursor:
            return cursor.fetchall()
        return None


sql_db = DatabaseConnection()


def connect_db():
    """Ensures the global database connection is active."""
    if not sql_db.connection or not sql_db.connection.is_connected():
        return sql_db._connect()
    return True


def disconnect_db():
    """Closes the global database connection."""
    sql_db.disconnect()


def execute_query(query, params=None):
    """Executes a query using the global database connection."""
    return sql_db.execute_query(query, params)


def fetch_one(query, params=None):
    """Fetches a single record using the global database connection."""
    return sql_db.fetch_one(query, params)


def fetch_all(query, params=None):
    """Fetches all records using the global database connection."""
    return sql_db.fetch_all(query, params)


def get_topics():
    """Fetches distinct topics selected for a specific exam."""
    query = """
    SELECT DISTINCT
        t.id AS topic_id,
        t.name AS topic_name,
        t.createdOn AS topic_created_on,
        t.updatedOn AS topic_updated_on
    FROM
        QuestionBank.Topic t
    JOIN
        QuestionBank.ExamTopicSelection ets ON t.id = ets.topicId
    WHERE
        ets.examId = 1
        AND ets.status = 1
        AND ets.deleted = 0
        AND t.deleted = 0;
    """
    return fetch_all(query)


query_video_items = """
SELECT
    vid_item.id AS video_item_id,
    vid_item.title AS video_title,
    chapter_node.name AS chapter_name,
    subject_node.name AS subject_name
FROM
    QuestionBank.Items vid_item
JOIN
    QuestionBank.TreeViewItemRelation tvir ON vid_item.id = tvir.itemId
JOIN
    QuestionBank.TreeViewItem chapter_node ON tvir.treeViewItemId = chapter_node.id
LEFT JOIN -- Use LEFT JOIN in case a 'chapter' is a top-level item with no subject parent in the tree
    QuestionBank.TreeViewItem subject_node ON chapter_node.parentId = subject_node.id
WHERE
    (
        vid_item.typeId = 9 -- 9 is 'LiveClasses' (often videos) from Appendix C
        -- OR vid_item.typeId = [another_video_type_id_if_any]
        -- OR EXISTS (SELECT 1 FROM VideoPlatform2.LiveVideoStream lvs WHERE lvs.itemId = vid_item.id) -- Alternative way to identify videos
    )
    AND IFNULL(vid_item.deleted, 0) = 0
    AND IFNULL(chapter_node.deleted, 0) = 0
    AND IFNULL(subject_node.deleted, 0) = 0 -- Only if you want to exclude videos whose subject node is deleted
LIMIT 10;
"""

TEST_PAPER_NAME_DEFAULT = "Reasoning Ability Sectional Test 04"
query_test_paper = """
SELECT
    t_config.title AS testPaperTitle,
    q_item.id AS questionItemId,
    q_item.title AS questionItemTitle,
    qd.data AS questionAndAnswerJson,
    tq.subQuestionId
FROM
    DeliveryDB.Test t_config
JOIN
    QuestionBank.TestQuestion tq ON t_config.id = tq.testId
JOIN
    QuestionBank.Items q_item ON tq.questionId = q_item.id
JOIN
    QuestionBank.ItemData qd ON q_item.id = qd.itemId
WHERE
    t_config.title = %(test_name)s
    AND q_item.typeId = 0 -- Assuming 0 is for standard questions
    AND IFNULL(t_config.deleted, 0) = 0
    AND IFNULL(tq.deleted, 0) = 0
    AND IFNULL(q_item.deleted, 0) = 0
LIMIT 1;
"""

query_user_practice_topics = """
SELECT
    pa.userId,
    pa.id AS practice_attempt_id, -- The ID of the specific practice session
    pa.examId AS practice_attempt_exam_id, -- Exam context for the practice attempt
    pa.sectionId AS practice_attempt_section_id, -- Section context for the practice attempt
    pa.totalTimeTaken, 
    pa.totalQuestions, 
    pa.correctAns,     
    pt.topicId,
    t.name AS topic_name
FROM
    QuestionBank.PracticeAttempt pa
JOIN
    QuestionBank.PracticeTopics pt ON pa.id = pt.practiceId
JOIN
    QuestionBank.Topic t ON pt.topicId = t.id
WHERE
    pa.userId = %(user_id)s -- Parameterized userId
ORDER BY
    pa.id, t.name; -- Optional: To see topics grouped by practice attempt
"""

query_topic_insights_by_user_section = """
SELECT
    s.id AS subjectId,
    ti.examId,                     -- Added examId for context if needed
    ess.id AS sectionId,           -- This is ExamSubjectSection.id
    ess.sectionName,               -- The desired sectionName
    s.name AS subjectName,
    c.id AS chapterId,
    c.name AS chapterName,
    t.id AS topicId,
    t.name AS topicName,
    ti.totalQ AS totalQuestions,
    ti.attemptedQ AS attemptedQuestions,
    ti.correct AS correctQuestions, -- Assuming the column name is correctQ from your screenshot
    ti.scoreP AS scorePercentage
FROM
    QuestionBank.TopicInsights ti
JOIN
    QuestionBank.Topic t ON ti.topicId = t.id
JOIN
    QuestionBank.Chapter c ON ti.chapterId = c.id
JOIN
    QuestionBank.Subject s ON c.subjectId = s.id
JOIN
    QuestionBank.ExamSubjectSection ess ON ti.sectionId = ess.id AND ti.examId = ess.examId -- Join condition
WHERE
    ti.userId = %(user_id)s -- Parameterized userId
    AND ti.sectionId IN (1, 2, 3, 24, 42, 43, 44, 45, 46, 47) -- Assuming sectionIds might still be fixed or passed differently
    AND ti.deleted = 0
    AND t.deleted = 0
    AND c.deleted = 0
    AND s.deleted = 0
    AND ess.deleted = 0 -- Assuming ExamSubjectSection also has a deleted flag
ORDER BY
    s.name, ess.sectionName, c.name, t.name; -- Adjusted order for easier processing
"""


def format_topic_insights(rows):
    """
    Formats the flat list of topic insights into a nested structure.
    Highest level: subjectName
    Next level: sectionName
    Next level: chapterName
    Innermost level: topicName with details (totalQuestions, attemptedQuestions, correctQuestions, scorePercentage)
    """
    if not rows:
        return []

    # Using dicts for easier lookup and modification
    subjects_map = {}

    for row in rows:
        subject_name = row["subjectName"]
        section_name = row["sectionName"]
        chapter_name = row["chapterName"]
        topic_name = row["topicName"]

        # Ensure subject exists
        if subject_name not in subjects_map:
            subjects_map[subject_name] = {
                "subjectName": subject_name,
                "sections": {},  # Using dict for sections for easier lookup
            }

        current_subject = subjects_map[subject_name]

        # Ensure section exists within the current subject
        if section_name not in current_subject["sections"]:
            current_subject["sections"][section_name] = {
                "sectionName": section_name,
                "chapters": {},  # Using dict for chapters for easier lookup
            }

        current_section = current_subject["sections"][section_name]

        # Ensure chapter exists within the current section
        if chapter_name not in current_section["chapters"]:
            current_section["chapters"][chapter_name] = {
                "chapterName": chapter_name,
                "topics": [],  # List of topics
            }

        current_chapter = current_section["chapters"][chapter_name]

        # Add topic details, converting Decimal to int/float
        current_chapter["topics"].append(
            {
                "topicName": topic_name,
                "totalQuestions": (
                    int(row["totalQuestions"])
                    if row["totalQuestions"] is not None
                    else 0
                ),
                "attemptedQuestions": (
                    int(row["attemptedQuestions"])
                    if row["attemptedQuestions"] is not None
                    else 0
                ),
                "correctQuestions": (
                    int(row["correctQuestions"])
                    if row["correctQuestions"] is not None
                    else 0
                ),
                "scorePercentage": (
                    float(row["scorePercentage"])
                    if row["scorePercentage"] is not None
                    else 0.0
                ),
            }
        )

    # Convert maps to lists for the final output structure
    result = []
    for subject_name, subject_data in subjects_map.items():
        sections_list = []
        for section_name, section_data in subject_data["sections"].items():
            chapters_list = []
            for chapter_name, chapter_data in section_data["chapters"].items():
                chapters_list.append(
                    {"chapterName": chapter_name, "topics": chapter_data["topics"]}
                )
            sections_list.append(
                {"sectionName": section_name, "chapters": chapters_list}
            )
        result.append({"subjectName": subject_name, "sections": sections_list})

    return result


query_test_questions_with_topics = """
SELECT
    items_q.id AS question_id,
    items_q.title AS question_title,
    item_data_content.data AS question_json_data,
    tq.subQuestionId AS test_sub_question_id,
    GROUP_CONCAT(DISTINCT topic.name SEPARATOR ', ') AS topic_names,
    GROUP_CONCAT(DISTINCT it.topicId SEPARATOR ', ') AS topic_ids
FROM
    QuestionBank.TestQuestion tq
JOIN
    QuestionBank.Items items_q ON tq.questionId = items_q.id AND items_q.typeId = 0
JOIN
    QuestionBank.ItemData item_data_content ON items_q.id = item_data_content.itemId
    AND item_data_content.usageId = 0
LEFT JOIN
    QuestionBank.ItemTopics it ON tq.questionId = it.itemId
                               AND tq.subQuestionId = it.subItemId
                               AND it.deleted = 0
LEFT JOIN
    QuestionBank.Topic topic ON it.topicId = topic.id AND topic.deleted = 0
WHERE
    tq.testId = %(test_id)s -- Parameterized testId
    AND tq.deleted = 0
    AND EXISTS (
        SELECT 1
        FROM QuestionBank.ItemAttributes ia_variant
        WHERE ia_variant.itemId = tq.testId
          AND ia_variant.itemType = 1
          AND ia_variant.attributeId = 15
          AND ia_variant.value = %(variant_value)s -- Parameterized variant value
          AND ia_variant.deleted = 0
    )
    AND EXISTS (
        SELECT 1
        FROM QuestionBank.ItemAttributes ia_year
        WHERE ia_year.itemId = tq.testId
          AND ia_year.itemType = 1
          AND ia_year.attributeId = 16
          AND ia_year.value = %(year_value)s -- Parameterized year value
          AND ia_year.deleted = 0
    )
GROUP BY
    items_q.id,
    items_q.title,
    item_data_content.data,
    tq.subQuestionId
ORDER BY
    items_q.id;
"""


def get_test_questions_with_topics(test_id, variant_value, year_value):
    """Fetches test questions with their associated topics for a given test ID, variant, and year."""
    params = {
        "test_id": test_id,
        "variant_value": variant_value,
        "year_value": year_value,
    }
    return fetch_all(query_test_questions_with_topics, params)


if __name__ == "__main__":
    RUN_TEST_PAPER_QUERY = True
    RUN_VIDEO_ITEMS_QUERY = False

    query_params_test_paper = {"test_name": TEST_PAPER_NAME_DEFAULT}

    try:
        if not connect_db():
            print("Failed to connect to the database. Exiting script.")
            exit()

        if RUN_TEST_PAPER_QUERY:
            print(
                f"\n--- Running Query 1: Fetching questions and answers for Test Paper: '{TEST_PAPER_NAME_DEFAULT}' ---"
            )
            results = fetch_all(query_test_paper, query_params_test_paper)
            if results:
                print(
                    f"Found {len(results)} questions for '{TEST_PAPER_NAME_DEFAULT}':"
                )
                for idx, row in enumerate(results, 1):
                    print(f"\n--- Question {idx} ---")
                    print(f"  Test Paper Title: {row['testPaperTitle']}")
                    print(f"  Question Item ID: {row['questionItemId']}")
                    print(f"  Question Item Title: {row['questionItemTitle']}")
                    if row["subQuestionId"] != 0:
                        print(f"  SubQuestion ID: {row['subQuestionId']}")
                    print(f"  Content (JSON):")
                    try:
                        content_json = json.loads(row["questionAndAnswerJson"])
                        print(json.dumps(content_json, indent=4))
                        if "question" in content_json:
                            print(f"    Question Text: {content_json['question']}")
                        if "answers" in content_json and isinstance(
                            content_json["answers"], list
                        ):
                            print("    Answer Options:")
                            for opt_idx, ans_option in enumerate(
                                content_json["answers"]
                            ):
                                if (
                                    isinstance(ans_option, dict)
                                    and "text" in ans_option
                                ):
                                    print(f"      {opt_idx + 1}. {ans_option['text']}")
                                else:
                                    print(f"      {opt_idx + 1}. {ans_option}")
                    except json.JSONDecodeError:
                        print("    Could not decode JSON content. Raw data:")
                        print(f"    {row['questionAndAnswerJson']}")
                    except TypeError:
                        print(
                            "    Content was None or not a string, cannot decode JSON."
                        )
                        print(f"    Raw data: {row['questionAndAnswerJson']}")
            else:
                print(
                    f"Query 1 executed, but no questions found for '{TEST_PAPER_NAME_DEFAULT}'."
                )

        if RUN_VIDEO_ITEMS_QUERY:
            print("\n--- Running Query 2: Fetching all video items ---")
            results_videos = fetch_all(query_video_items)

            if results_videos:
                print(f"Found {len(results_videos)} video items:")
                for idx, row in enumerate(results_videos, 1):
                    print(f"\n--- Video Item {idx} (ID: {row['video_item_id']}) ---")
                    print(f"  Video Title: {row['video_title']}")
                    print(f"  Chapter Name: {row['chapter_name']}")
                    print(f"  Subject Name: {row.get('subject_name', 'N/A')}")
            else:
                print("Query 2 executed, but no video items found.")

        if not RUN_TEST_PAPER_QUERY and not RUN_VIDEO_ITEMS_QUERY:
            print(
                "\nNo queries selected to run. Please set RUN_TEST_PAPER_QUERY or RUN_VIDEO_ITEMS_QUERY to True."
            )

    except Error as e:
        print(f"Database operational error: {e}")
    except Exception as ex:
        print(f"An unexpected error occurred: {ex}")
    finally:
        disconnect_db()
    print("\n--- End of Query ---")

# results = get_test_questions_with_topics(2252194, '2', '2020')
# if results:
#     print(f"\n--- Test Questions with Topics (Test ID: 2252194, Variant: '2', Year: '2020') ---")
#     for idx, row in enumerate(results, 1):
#         print(f"\n--- Item {idx} ---")
#         # print(f"  Question ID: {row['question_id']}") # Uncomment to print all data
#         # print(f"  Question Title: {row['question_title']}") # Uncomment to print all data
#         # print(f"  Question JSON Data: {row['question_json_data']}") # Uncomment to print all data
#         # print(f"  Test Sub Question ID: {row['test_sub_question_id']}") # Uncomment to print all data
#         print(f"  Topic Names: {row.get('topic_names', 'N/A')}")
#         print(f"  Topic IDs: {row.get('topic_ids', 'N/A')}")
# else:
#     print("No test questions with topics found for the given parameters.")
