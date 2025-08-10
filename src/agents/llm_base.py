from openai import OpenAI
import os
from dotenv import load_dotenv

path = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(path, ".env"))


class LLM_Router:
    def __init__(self, openai_model_name="o4-mini", temperature=1):
        self.llm = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.openai_model_name = openai_model_name
        self.temperature = temperature

    def response_parser(self, response):
        # print(response.choices[0].message.content)
        return response.choices[0].message.content

    def response_parser_4o(self, response):
        # print("hello world")
        import re

        response = response
        start = response.find("{")
        end = response.rfind("}") + 1

        response = response[start:end]
        return response.strip()

    def initialise_llm(self, api_key):
        self.llm = OpenAI(api_key=api_key)

    def step(self, prompt):
        print("generating response...")
        response = self.llm.chat.completions.create(
            model=self.openai_model_name,
            messages=[{"role": "user", "content": prompt}],
            temperature=self.temperature,
        )

        response = self.response_parser_4o(response=response.choices[0].message.content)

        return response


#
# llm = LLM()
# response = llm.step("what is your name")
# print(response)
