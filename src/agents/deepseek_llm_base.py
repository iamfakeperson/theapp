from openai import OpenAI
import os
from dotenv import load_dotenv

path = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(path, ".env"))


class DeepSeek_LLM_Router:
    def __init__(self, model_name="deepseek-chat", temperature=1):
        self.llm = OpenAI(
            api_key=os.getenv("DEEPSEEK_API_KEY"), base_url="https://api.deepseek.com"
        )
        self.model_name = model_name
        self.temperature = temperature

    def response_parser(self, response):
        return response.choices[0].message.content

    def response_parser_4o(self, response):
        import re

        start = response.find("{")
        end = response.rfind("}") + 1
        response = response[start:end]
        return response.strip()

    def initialise_llm(self, api_key):
        self.llm = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")

    def step(self, prompt):
        print("generating response...")
        response = self.llm.chat.completions.create(
            model=self.model_name,
            messages=[
                {"role": "system", "content": "You are a helpful assistant"},
                {"role": "user", "content": prompt},
            ],
            temperature=self.temperature,
        )
        response = self.response_parser_4o(response=response.choices[0].message.content)
        return response
