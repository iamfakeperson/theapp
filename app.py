from fastapi import FastAPI
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware

from typing import Optional, Dict, Any, List
from src.database.mongo import (
    log_error,
    get_conversations_by_user_id,
    get_messages_by_conversation_id,
    calculate_avg_difficulty,
)

from src.executors.run_video_topic import VideoTopicController as VideoTopicProcessor
from fastapi import HTTPException

# Import DifficultyController
from src.executors.run_difficulty_assessment import DifficultyController

# Import StudyPlanController
from src.executors.run_study_plan import StudyPlanController

# Import PlannerController
from src.executors.run_planner import PlannerController
from src.executors.run_risk_adjustment_factor import IPMATRiskAdjustmentFactorController

# from database.sql import TEST_PAPER_NAME_DEFAULT # No longer needed here

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class StudyPlanRequest(BaseModel):
    user_id: int


class PlanRequest(BaseModel):
    user_input: str
    user_id: int
    conversationId: str
    authToken: Optional[str] = None


@app.post("/process_video_topics")
async def process_video_topics_endpoint():
    try:
        processor = VideoTopicProcessor()
        # You can pass custom topics if needed, e.g., topics=["custom topic 1", "custom topic 2"]
        # Otherwise, it will use the default topics defined in VideoTopicController
        results = processor.process_videos_and_get_topics()

        if "message" in results and "Failed to connect" in results["message"]:
            raise HTTPException(status_code=503, detail=results["message"])
        if "message" in results and "No video items found" in results["message"]:
            raise HTTPException(status_code=404, detail=results["message"])
        if (
            "message" in results
            and "Error fetching video details" in results["message"]
        ):
            raise HTTPException(status_code=500, detail=results["message"])

        return results
    except HTTPException as http_exc:
        # Re-raise HTTPException to let FastAPI handle it
        raise http_exc
    except Exception as e:
        error_message = (
            f"An unexpected error occurred during video topic processing: {str(e)}"
        )
        print(error_message)
        # Log the error if you have a general error logging mechanism
        # log_error(session_id="video_topic_processing", user_input="N/A", error_message=error_message)
        raise HTTPException(status_code=500, detail=error_message)


class AssessQuestionRequest(BaseModel):
    test_id: str
    year: str


@app.post("/assess_question_difficulty")
async def assess_question_difficulty(request: AssessQuestionRequest):
    try:
        controller = DifficultyController()
        controller.process_questions_from_db(request.test_id, request.year)
        return {"status": "processing started"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/generate_study_plan")
async def generate_study_plan_endpoint(request: StudyPlanRequest):
    try:
        controller = StudyPlanController()

        user_id = request.user_id
        # student_details = request.student_data # Removed as student_data is no longer part of StudyPlanRequest

        # The controller's generate_study_plan method will be updated to expect only user_id
        response = controller.generate_study_plan(user_id=user_id)

        return response  # Should be like {"study_plan": ...}

    except ValueError as ve:  # Catch ValueErrors raised by the controller
        error_message = f"Input error: {str(ve)}"
        print(error_message)
        # Consider logging with user_id if available
        # log_error(user_id=str(user_id), error_message=error_message)
        raise HTTPException(
            status_code=400, detail=error_message
        )  # 400 for bad request
    except ConnectionError as ce:  # Catch ConnectionErrors raised by the controller
        error_message = f"Database connection error: {str(ce)}"
        print(error_message)
        # log_error(user_id=str(user_id), error_message=error_message)
        raise HTTPException(
            status_code=503, detail=error_message
        )  # 503 for service unavailable
    except Exception as e:
        error_message = (
            f"An unexpected error occurred during study plan generation: {str(e)}"
        )
        print(error_message)
        # log_error(user_id=str(user_id), error_message=error_message)
        raise HTTPException(status_code=500, detail=error_message)


from src.database.userExam import get_student_data


@app.post("/plan")
async def plan_endpoint(request: PlanRequest):
    try:
        student_data = get_student_data(token=request.authToken)
        exam_name = None
        exam_id = None
        if student_data:
            user_exams = student_data.get("data", {}).get("user_exams")
            if user_exams and isinstance(user_exams, list) and user_exams:
                first_exam_dict = user_exams[0]
                if (
                    first_exam_dict
                    and isinstance(first_exam_dict, dict)
                    and first_exam_dict
                ):
                    # Dynamically extract the first value from the exam dictionary
                    exam_name = next(iter(first_exam_dict.values()), None)
                    exam_id = next(iter(first_exam_dict.keys()), None)

        if not exam_name:
            raise ValueError("Could not determine exam name from user data.")

        controller = PlannerController()
        response = controller.execute_plan(
            user_input=request.user_input,
            user_id=request.user_id,
            conversationId=request.conversationId,
            exam_name=exam_name,
            authToken=request.authToken,
            exam_id=exam_id,
        )
        return response
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        error_message = f"An unexpected error occurred during planning: {str(e)}"
        print(error_message)
        # log_error(user_id=str(request.user_id), error_message=error_message)
        raise HTTPException(status_code=500, detail=error_message)


@app.get("/conversations/{user_id}")
async def get_user_conversations(user_id: str):
    try:
        # The function from mongo.py expects a string.
        # FastAPI path parameters are strings by default, so no conversion is needed.
        conversations = get_conversations_by_user_id(user_id)
        if not conversations:
            # Optional: Return a 404 if no conversations are found for the user
            # This depends on whether an empty list is a valid response or an error condition.
            # For now, returning an empty list is standard practice.
            pass
        return conversations
    except Exception as e:
        error_message = f"An unexpected error occurred while fetching conversations for user {user_id}: {str(e)}"
        print(error_message)
        # You might want to log this error as well, perhaps with a dedicated logger
        # log_error(session_id="N/A", user_input=f"get_conversations for {user_id}", error_message=error_message)
        raise HTTPException(
            status_code=500, detail="An internal server error occurred."
        )


@app.get("/messages/{conversation_id}")
async def get_conversation_messages_endpoint(conversation_id: str):
    try:
        messages = get_messages_by_conversation_id(conversation_id)
        return messages
    except Exception as e:
        error_message = f"An unexpected error occurred while fetching messages for conversation {conversation_id}: {str(e)}"
        print(error_message)
        raise HTTPException(
            status_code=500, detail="An internal server error occurred."
        )


@app.post("/calculate-avg-difficulty")
async def calculate_avg_difficulty_endpoint():
    try:
        result = calculate_avg_difficulty()
        return result
    except Exception as e:
        error_message = f"An unexpected error occurred during average difficulty calculation: {str(e)}"
        print(error_message)
        raise HTTPException(status_code=500, detail=error_message)


@app.post("/run-risk-adjustment")
async def run_risk_adjustment_endpoint():
    try:
        ipmat_controller = IPMATRiskAdjustmentFactorController()
        ipmat_result = ipmat_controller.run_adjustment()

        return {"ipmat_adjustment": ipmat_result}
    except Exception as e:
        error_message = f"An unexpected error occurred during risk adjustment: {str(e)}"
        print(error_message)
        raise HTTPException(status_code=500, detail=error_message)


class QuestionGenerationRequest(BaseModel):
    exam_name: str
    topic_name: str
    no_of_questions: int
    sample_questions: Optional[List[str]] = []


from src.executors.run_question_generation import QuestionGenerationController


@app.post("/generate-questions")
async def generate_questions_endpoint(request: QuestionGenerationRequest):
    try:
        controller = QuestionGenerationController()
        response = controller.generate_questions(
            exam_name=request.exam_name,
            topic_name=request.topic_name,
            no_of_questions=request.no_of_questions,
            sample_questions=request.sample_questions,
        )
        return response
    except ValueError as ve:
        error_message = f"Input error: {str(ve)}"
        print(error_message)
        raise HTTPException(status_code=400, detail=error_message)
    except Exception as e:
        error_message = (
            f"An unexpected error occurred during question generation: {str(e)}"
        )
        print(error_message)
        raise HTTPException(status_code=500, detail=error_message)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8080)
