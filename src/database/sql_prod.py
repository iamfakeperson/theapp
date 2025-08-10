import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv
import os

path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
load_dotenv(os.path.join(path, ".env"))

DB_HOST = os.getenv("DB_HOST_PROD")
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


def get_student_data(user_id):
    """Fetches topic insights for a given user."""
    query = """
    SELECT
        s.id AS subjectId,
        ti.examId,
        ess.id AS sectionId,
        ess.sectionName,
        s.name AS subjectName,
        c.id AS chapterId,
        c.name AS chapterName,
        t.id AS topicId,
        t.name AS topicName,
        ti.totalQ AS totalQuestions,
        ti.attemptedQ AS attemptedQuestions,
        ti.correct AS correctQuestions,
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
        QuestionBank.ExamSubjectSection ess ON ti.sectionId = ess.id AND ti.examId = ess.examId
    WHERE
        ti.userId = %(user_id)s
        AND ti.deleted = 0
        AND t.deleted = 0
        AND c.deleted = 0
        AND s.deleted = 0
        AND ess.deleted = 0
    ORDER BY
        s.name, ess.sectionName, c.name, t.name;
    """
    params = {"user_id": user_id}
    return fetch_all(query, params)


def get_package_ids(user_id):
    """Fetches package IDs for a given user."""
    query = """
    SELECT packageId
    FROM ECommerce.PackageUnlocked
    WHERE childOf = 0
      AND domainId = -100
      AND userId = %(user_id)s;
    """
    params = {"user_id": user_id}
    return fetch_all(query, params)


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
