# AI-Powered Educational Platform

This project is an AI-powered educational platform designed to provide students with a personalized learning experience. The platform is built using FastAPI and integrates with a MongoDB database for conversation management and user data storage.

## Project Structure

- **agents/**: Contains the core logic for the AI agents.
  - `academic_assistant_agent.py`: Handles student questions and provides academic assistance.
  - `difficulty_agent.py`: Assesses the difficulty of questions.
  - `planner_agent.py`: Creates study plans for students.
  - `question_generation_agent.py`: Generates practice questions for students.
  - `risk_adjustment_agent.py`: Adjusts the difficulty of questions based on student performance.
  - `study_plan_agent.py`: Generates personalized study plans for students.
  - `video_topic_agent.py`: Identifies relevant topics for a given video.

- **app.py**: The main entry point for the FastAPI application. It defines the API endpoints and handles incoming requests.

- **prompts/**: Contains prompt templates used by the agents.
  - `prompts.py`: Defines the prompt templates used by the various agents.

- **database/**: Contains modules for database interactions.
  - `mongo.py`: Handles conversation storage and retrieval from MongoDB.
  - `sql.py`: Handles interactions with a SQL database.

## Features

- **Personalized Study Plans**: Generates personalized study plans for students based on their performance and goals.
- **Question Generation**: Generates practice questions for students to help them prepare for exams.
- **Difficulty Assessment**: Assesses the difficulty of questions to provide students with a more accurate understanding of their performance.
- **Risk Adjustment**: Adjusts the difficulty of questions based on student performance to provide a more personalized learning experience.
- **Video Topic Identification**: Identifies relevant topics for a given video to help students find the most relevant content.

## Setup Instructions

1. **Clone the Repository**:
   ```bash
   git clone <repository-url>
   cd <repository-directory>
   ```

2. **Create and Activate Virtual Environment**:
   ```bash
   # On Windows
   python -m venv venv
   .\venv\Scripts\activate

   # On macOS/Linux
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install Dependencies**:
   Ensure you have Python 3.7+ installed. Then, install the required packages:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure MongoDB**:
   Set up a MongoDB instance and configure the connection details in the `database/mongo.py` file.

5. **Configure SQL Database**:
   Set up a SQL database and configure the connection details in the `database/sql.py` file.

6. **Run the Application**:
   Start the FastAPI server using Uvicorn:
   ```bash
   uvicorn app:app --host 0.0.0.0 --port 8080
   ```

7. **Access the API**:
   The API will be available at `http://localhost:8080`.

## API Endpoints

- **POST /process_video_topics**: Processes a list of videos and identifies relevant topics for each video.
- **POST /assess_question_difficulty**: Assesses the difficulty of a list of questions.
- **POST /generate_study_plan**: Generates a personalized study plan for a student.
- **POST /plan**: Creates a study plan for a student.
- **GET /conversations/{user_id}**: Retrieves a list of conversations for a given user.
- **GET /messages/{conversation_id}**: Retrieves a list of messages for a given conversation.
- **POST /calculate-avg-difficulty**: Calculates the average difficulty of a list of questions.
- **POST /run-risk-adjustment**: Adjusts the difficulty of a list of questions based on student performance.
- **POST /generate-questions**: Generates a list of practice questions for a student.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

## Contributing

Contributions are welcome! Please fork the repository and submit a pull request for any improvements or bug fixes.

## Contact

For any questions or issues, please contact [Your Name] at [Your Email].
