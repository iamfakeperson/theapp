import sys
import os

# Add root directory to sys.path
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

from src.agents.video_topic_agent import VideoTopicAgent
from src.utils.logger import Logger

# Import necessary components from database.sql
# We are not importing VIDEO_ITEM_IDS_TO_FETCH as this script will define its own list.
from src.database.sql import (
    connect_db,
    disconnect_db,
    fetch_all,
    # query_video_items,  # This will be defined locally now
    sql_db,  # Import for the finally block to check connection
    get_topics,  # Import for fetching topics dynamically
)

from src.database.mongo import create_video_topic_document, get_all_video_topics

# New SQL query for fetching specific video items
query_specific_video_items = """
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
LEFT JOIN
    QuestionBank.TreeViewItem subject_node ON chapter_node.parentId = subject_node.id AND IFNULL(subject_node.deleted, 0) = 0
WHERE
    vid_item.id IN (
       2580742, 2580743, 2580744, 2580745, 2580746, 2580747, 2580748, 2580749, 2580750, 2580751, 2580752
    )
    AND vid_item.typeId = 9
    AND IFNULL(vid_item.deleted, 0) = 0
    AND IFNULL(tvir.deleted, 0) = 0
    AND IFNULL(chapter_node.deleted, 0) = 0
ORDER BY
    vid_item.id;
"""
logger = Logger()


class VideoTopicController:
    def __init__(self):
        super().__init__()
        self.video_topic_agent = VideoTopicAgent()

    def process_videos_and_get_topics(self, topics_for_agent=None):
        """
        Fetches video items from the database using query_video_items,
        then gets relevant topics for each using the VideoTopicAgent.
        Topics are fetched dynamically if not provided.
        Saves each relevant topic to MongoDB.
        """
        all_results = []
        video_details_list = []  # Initialize video_details_list

        if not connect_db():
            logger.log(
                "Failed to connect to the database.",
                color="red",
                role="VideoTopicController",
            )
            return {
                "processed_videos": all_results,
                "message": "Failed to connect to the database.",
            }

        # Fetch topics dynamically if not provided
        if topics_for_agent is None:
            try:
                logger.log(
                    "Fetching topics from database...",
                    color="blue",
                    role="VideoTopicController",
                )
                db_topics = get_topics()
                if db_topics:
                    # Assuming get_topics returns a list of dicts, e.g., [{'name': 'Topic1'}, {'name': 'Topic2'}]
                    # And we need a list of topic names. Adjust if the structure is different.
                    # Let's assume the topic name is in a 'name' or 'topicName' or 'title' field.
                    # Based on `SELECT * FROM QuestionBank.Topic`, it's likely 'name' or 'title'.
                    # We'll try to be flexible.
                    processed_topics = []
                    for topic_row in db_topics:
                        if "topic_name" in topic_row:
                            processed_topics.append(topic_row["topic_name"])
                        elif "name" in topic_row:
                            processed_topics.append(topic_row["name"])
                        elif "title" in topic_row:
                            processed_topics.append(topic_row["title"])
                        elif "topicName" in topic_row:  # another common possibility
                            processed_topics.append(topic_row["topicName"])
                        # Add more checks if other column names are possible for the topic string

                    if processed_topics:
                        topics_for_agent = processed_topics
                        logger.log(
                            f"Successfully fetched {len(topics_for_agent)} topics: {topics_for_agent}",
                            color="green",
                            role="VideoTopicController",
                        )
                    else:
                        logger.log(
                            "Fetched topics from DB, but could not extract topic names. Using fallback.",
                            color="yellow",
                            role="VideoTopicController",
                        )
                        topics_for_agent = [
                            "introduction",
                            "key concepts",
                            "summary",
                            "applications",
                        ]  # Fallback
                else:
                    logger.log(
                        "No topics found in database or failed to fetch. Using fallback topics.",
                        color="yellow",
                        role="VideoTopicController",
                    )
                    topics_for_agent = [
                        "introduction",
                        "key concepts",
                        "summary",
                        "applications",
                    ]  # Fallback
            except Exception as e:
                logger.log(
                    f"Error fetching topics from database: {str(e)}. Using fallback topics.",
                    color="red",
                    role="VideoTopicController",
                )
                topics_for_agent = [
                    "introduction",
                    "key concepts",
                    "summary",
                    "applications",
                ]  # Fallback

        try:
            logger.log(
                "Fetching video items from DB using query_specific_video_items...",
                color="blue",
                role="VideoTopicController",
            )
            # Using the new query defined in this file
            results_from_db = fetch_all(query_specific_video_items)

            if results_from_db:
                logger.log(
                    f"Successfully fetched {len(results_from_db)} video item(s).",
                    color="green",
                    role="VideoTopicController",
                )
                for row in results_from_db:
                    video_details_list.append(
                        {
                            "video_id": row["video_item_id"],
                            "video_title": row["video_title"],
                            "chapter_name": row.get("chapter_name", "N/A"),
                            "subject_name": row.get("subject_name", "N/A"),
                        }
                    )
            else:
                logger.log(
                    "No video items found in DB with query_video_items.",
                    color="yellow",
                    role="VideoTopicController",
                )
                # disconnect_db() is called in finally
                return {
                    "processed_videos": all_results,
                    "message": "No video items found in the database.",
                }

        except Exception as e:
            logger.log(
                f"Error fetching video details from DB: {str(e)}",
                color="red",
                role="ERROR",
            )
            # disconnect_db() is called in finally
            return {
                "processed_videos": all_results,
                "message": f"Error fetching video details: {str(e)}",
            }
        finally:
            if sql_db.connection and sql_db.connection.is_connected():
                disconnect_db()

        if not video_details_list:
            logger.log(
                "No video details populated. Cannot process for topics.",
                color="yellow",
                role="VideoTopicController",
            )
            return {
                "processed_videos": all_results,
                "message": "No video details to process.",
            }

        for video_info in video_details_list:
            try:
                logger.log(
                    f"Requesting relevant topics for video ID: {video_info['video_id']}, Title: '{video_info['video_title']}'",
                    color="neon_blue",
                    role="VideoTopicController",
                )

                # Call the agent with the fetched video details
                response = self.video_topic_agent.execute(
                    video_title=video_info["video_title"],
                    chapter_name=video_info["chapter_name"],
                    subject_name=video_info["subject_name"],
                    topics=topics_for_agent,  # Using common topics for all videos here
                )

                res_back = response.get(
                    "response"
                )  # Assuming agent returns a dict with "response" key

                if res_back:
                    logger.log(
                        f"Agent found relevant topics for video ID {video_info['video_id']}: {res_back}",
                        color="neon_green",
                        role="VideoTopicController",
                    )

                    # Ensure res_back is a list, even if agent might sometimes return a single string
                    # (though agent is prompted for a list)
                    current_relevant_topics = []
                    if isinstance(res_back, str):
                        current_relevant_topics = [res_back]
                    elif isinstance(res_back, list):
                        current_relevant_topics = res_back
                    else:
                        logger.log(
                            f"Agent response 'res_back' is not a list or string for video_id: {video_info['video_id']}. Response: {res_back}. Skipping MongoDB document creation for this video.",
                            color="yellow",
                            role="VideoTopicController",
                        )

                    # Filter out any non-string or empty string topics from current_relevant_topics
                    valid_topics = [
                        topic
                        for topic in current_relevant_topics
                        if isinstance(topic, str) and topic.strip()
                    ]

                    if valid_topics:
                        try:
                            logger.log(
                                f"Creating MongoDB document for video_id: {video_info['video_id']} with topics: {valid_topics}",
                                color="blue",
                                role="VideoTopicController",
                            )
                            create_video_topic_document(
                                relevant_topic=valid_topics,  # Pass the list of topics
                                video_topic=video_info["video_title"],
                                subject=video_info["subject_name"],
                                chapter=video_info["chapter_name"],
                                video_id=str(
                                    video_info["video_id"]
                                ),  # Ensure video_id is a string
                            )
                            logger.log(
                                f"Successfully created MongoDB document for video_id: {video_info['video_id']} with topics: {valid_topics}",
                                color="green",
                                role="VideoTopicController",
                            )
                        except Exception as mongo_e:
                            logger.log(
                                f"Error creating MongoDB document for video_id: {video_info['video_id']} with topics: {valid_topics}. Error: {mongo_e}",
                                color="red",
                                role="ERROR",
                            )
                    else:
                        logger.log(
                            f"No valid topics to save for video_id: {video_info['video_id']}",
                            color="yellow",
                            role="VideoTopicController",
                        )
                else:
                    logger.log(
                        f"No relevant topics found or agent response was empty for video ID {video_info['video_id']}.",
                        color="yellow",
                        role="VideoTopicController",
                    )

                all_results.append(
                    {
                        "video_id": video_info["video_id"],
                        "video_title": video_info["video_title"],
                        "chapter_name": video_info["chapter_name"],
                        "subject_name": video_info["subject_name"],
                        "relevant_topics_payload": res_back,  # Store the agent's direct response
                    }
                )

            except Exception as e:
                error_message = f"Error processing video ID {video_info.get('video_id', 'N/A')} (Title: {video_info.get('video_title', 'N/A')}): {str(e)}"
                logger.log(error_message, color="red", role="ERROR")
                all_results.append(
                    {
                        "video_id": video_info.get("video_id", "N/A"),
                        "video_title": video_info.get("video_title", "N/A"),
                        "error": str(e),
                    }
                )

        return {"processed_videos": all_results}
