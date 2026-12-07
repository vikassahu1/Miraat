from core_logic.LLM.llm_endpoint import llm
from core_logic.Accessories.exception import CustomException
import structlog
from langchain_core.prompts import ChatPromptTemplate
from langchain.output_parsers import PydanticOutputParser
from app.services.config import BROAD_CATERGORY_THRESHOLD, SUBCATEGORY_THRESHOLD


from app.services.schemas import Verdict, QuestionGenerationPlan
import os
import json
import sys


log = structlog.get_logger()


class ConversationService:
    def __init__(self, knowledge_base: dict):
        self.knowledge_base = knowledge_base
        try:
            self.llm_client = llm
            self.parser = PydanticOutputParser(pydantic_object=Verdict)
            self.structured_llm_verdict = self.llm_client.with_structured_output(Verdict)
            self.structured_llm_plan = self.llm_client.with_structured_output(QuestionGenerationPlan) 
        except Exception:
            self.llm_client = None
            self.parser = None
            self.structured_llm_verdict = None
            self.structured_llm_plan = None
            log.error("llm_client_init_failed", exc_info=True)


    def _make_llm_call(self, system_prompt: str, user_prompt: str) -> str:
        if not self.llm_client:
            return "Error: LLM not available."
        try:
            # Compose the prompt for Gemini
            prompt = f"{system_prompt}\n\n{user_prompt}"
            response = self.llm_client.invoke(prompt)
            return response.content if hasattr(response, 'content') else str(response)
        except Exception as e:
            log.error("llm_call_failed", exc_info=True)
            raise CustomException(e, sys)



    def generate_probing_question(self, initial_text: str) -> str:
        """
        Generates a simple, open-ended question to encourage the user to elaborate.
        This is the first step in the priming conversation.
        """
        system_prompt = (
            "You are an empathetic AI assistant. A user has just shared their initial feeling. "
            "Your ONLY job is to ask one simple, open-ended question to encourage them to elaborate on the IMPACT this feeling is having on their daily life. "
            "Do not give advice. Do not analyze. "
            "Ask the question directly, but make it warm, and empathetic. "
            "NOTE: Some words in the text will appear in square brackets like [this]; these are placeholders for sensitive information that has been redacted for privacy. Do not ask about or reference these placeholders."
            "VERY CRITICAL:Also even if by accidently the text contains PII information like Names, Phone numbers, Emails, Credit Card numbers etc, do not ask about or reference these details. NEVER USE THESE INFO IN REPLY ANYHOW (Person Names, Phone numbers, Emails, Credit Card numbers)"
        )
        user_prompt = f"User's initial feeling: \"{initial_text}\"\n\nGenerate the probing question:"
        
        fallback_question = "Thank you for sharing. Could you tell me a bit more about how this has been affecting your day-to-day life?"
        
        try:
            question = self._make_llm_call(system_prompt, user_prompt)
            # Basic cleanup of the LLM output
            return question.strip().strip('"') if question and "Error" not in question else fallback_question
        except Exception:
            return fallback_question



    def _get_description(self, category: str) -> str:
        description = self.knowledge_base.get(category)
        if not description:
            raise Exception(f"Trying to get discription of Category: '{category}' not found in knowledge base.")
        return description['description']


    def _get_subcategory_description(self, subcategory: str, broad_category: str) -> str:
        category_info = self.knowledge_base.get(broad_category)
        if not category_info:
            raise Exception(f"Trying to get subcategory '{subcategory}' of Broad Category '{broad_category}' not found in knowledge base.")
        subcat_info = category_info.get('Subcategories', {}).get(subcategory)
        if not subcat_info:
            raise Exception(f"Trying to get discription of Subcategory: '{subcategory}' not found in knowledge base under Broad Category '{broad_category}'.")
        return subcat_info['description']




    def _get_subcategories(self, category: str) -> list:
        category_info = self.knowledge_base.get(category)
        if not category_info:
            raise Exception(f"Trying to get subcategories of Category '{category}' not found in knowledge base.")
        return list(category_info.get('Subcategories', {}).keys())
    



    def evaluate_user_answer(self, session_data: dict) -> dict:
        if not self.llm_client or not self.parser:
            log.error("llm_unavailable")
            return {}

        # Get the belief and conversation history from the session data 
        belief_state = session_data.get('belief_state') or {}
        conversation_history = session_data.get('conversation_history', [])
        
        # TODO: If belief is more less than 2 
        if len(belief_state) < 1 or len(conversation_history) < 2: return {}

        candidates = list(belief_state.keys())
        last_question = next((turn['content'] for turn in reversed(conversation_history) if turn['role'] == 'assistant'), None)
        last_answer = conversation_history[-1]['content']
        current_status = session_data.get('status')

        if not last_question: return {}

        context_definitions = ""

        if current_status == "refining_sub":
            broad_category  = session_data.get('final_category')
            for subcat in candidates:
                description = self._get_subcategory_description(subcat,broad_category)
                context_definitions += f"Possibility: '{subcat}'\nDescription: \"{description}\"\n\n"
        else:
            for category in candidates:
                description = self._get_description(category)
                context_definitions += f"Possibility: '{category}'\nDescription: \"{description}\"\n\n"

        # --- The Prompt now explicitly includes formatting instructions from the parser ---
        prompt = ChatPromptTemplate.from_messages([
            ("system", 
             "You are a logical analyst. Your task is to determine which of several possibilities a user's statement supports. "
             "You must provide your answer in the specified JSON format.\n"
             "{format_instructions}"), # <-- The magic instruction is injected here
            ("human", 
             "Analyze the conversation and context below. Then, format your response according to the instructions.\n\n"
             "---CONTEXT---\n{definitions}\n\n"
             "---CONVERSATION---\n"
             "Question Asked: \"{question}\"\n"
             "User's Answer: \"{answer}\"")
        ])
        
        # The chain now pipes the LLM output directly into the parser
        chain = prompt | self.llm_client | self.parser

        try:
            # The parser gets the format instructions and injects them into the prompt
            verdict_object: Verdict = chain.invoke({
                "definitions": context_definitions,
                "question": last_question,
                "answer": last_answer,
                "format_instructions": self.parser.get_format_instructions(),
            })
            
            return verdict_object.model_dump()

        except Exception:
            log.warning("answer_evaluation_failed", exc_info=True)
            return {}






    def update_belief_state(self, session_data: dict, evaluation: dict) -> dict:

        # Extracted data from the evaluated verdict 
        supported_category = evaluation.get("supported_category")
        confidence = evaluation.get("confidence_score", 0.5) # Default to neutral confidence
        current_candidates = session_data.get('belief_state') or {}

        # Validate that the returned category is one we are actually considering
        if not supported_category or supported_category not in current_candidates:
            log.warning("evaluation_category_unknown")
            return session_data # Make no changes if the verdict is invalid

        new_scores = {}
        # Apply a weighted update. A higher confidence verdict has a stronger effect.

        #  TODO: Need to tune these multipliers based on real-world testing.
        for category, score in current_candidates.items():
            if category == supported_category:
                # Boost the winner
                new_scores[category] = score * (1 + confidence) 
            else:
                # Penalize the losers, but less harshly
                new_scores[category] = score * (1 - (confidence * 0.5))

        # Normalize the scores so they sum to 1.0
        total_new_score = sum(new_scores.values())
        if total_new_score > 0:
            normalized_scores = {cat: score / total_new_score for cat, score in new_scores.items()}
            session_data['belief_state'] = dict(sorted(
                normalized_scores.items(), key=lambda item: item[1], reverse=True
            ))
        
        
        return session_data

    def check_funnel_completion(self, session_data: dict) -> str | None:
        candidates = session_data.get('belief_state') or {}
        status = session_data.get('status') 

        if not candidates:
            log.warning("belief_state_empty")
            return None

        sorted_candidates = list(candidates.items())
        top_candidate_name, top_candidate_score = sorted_candidates[0]
        
        if (
            (status == "refining_broad" and top_candidate_score >= BROAD_CATERGORY_THRESHOLD) or
            (status == "refining_sub" and top_candidate_score >= SUBCATEGORY_THRESHOLD)
        ):
            return top_candidate_name

        return None

    def generate_differentiating_question(self, session_data: dict) -> str:
        """
        "CHAIN OF THOUGHT" IMPLEMENTATION: The heart of the diagnostic funnel.
        Forces the LLM to first reason about a strategy and then generate a question,
        ensuring the highest possible relevance and accuracy.
        """
        

        # --- 1. Extract Context ---
        belief_state = session_data.get('belief_state') or {}
        conversation_history = session_data.get('conversation_history', [])
        current_status = session_data.get('status')
        
        # We may proceed to render test for final assessment if just one
        if not belief_state or len(belief_state) < 2:
            return "Thank you for your responses. Let's move on to the final part of the assessment."

        # Top 2 candidates
        top_candidates = sorted(belief_state.keys(), key=lambda k: belief_state[k], reverse=True)[:2]
        
        #* FOR BROAD CATEGORY: Preparing the context definitions (Disorder : Discription) of disorder for the prompt 
        context_definitions = ""
        if current_status == "refining_sub":
            broad_category  = session_data.get('final_category')
            for subcat in top_candidates:
                description = self._get_subcategory_description(subcat,broad_category)
                context_definitions += f"Theme: '{subcat}'\nDescription: \"{description}\"\n\n"
        else:
            for category in top_candidates:
                description = self._get_description(category)
                context_definitions += f"Theme: '{category}'\nDescription: \"{description}\"\n\n"
        
        # Preparing the formatted conversation for the prompt
        formatted_history = ""
        recent_turns = conversation_history[-6:] # Use more history for better context
        for turn in recent_turns:
            role = "User" if turn.get('role') == 'user' else "AI Assistant"
            content = turn.get('content', '')
            formatted_history += f"{role}: {content}\n"

        # --- 2. The Chain of Thought Prompt & Structured Output ---
        # Make sure you have self.structured_llm_plan = self.llm.with_structured_output(QuestionGenerationPlan)
        prompt = ChatPromptTemplate.from_messages([
            ("system",
             "You are a master clinical intake strategist. Your goal is to determine the most effective question to ask next to clarify a user's situation. "
             "You will first form an internal 'reasoning' of what to probe, and then formulate the question. "
             "Your response MUST use the 'QuestionGenerationPlan' tool."),
            ("human",
             "---CONVERSATION HISTORY---\n{history}\n\n"
             "---CANDIDATE THEMES TO DIFFERENTIATE---\n{definitions}\n\n"
             "---YOUR TASK---\n"
             "1. **Reasoning:** Look at the user's last statement. What is the most important piece of information to get next to tell the two themes apart? Is it about timing, triggers, physical vs. emotional feelings, etc.? Write this down as your internal reasoning.\n"
             "2. **Next Question:** Based on your reasoning, formulate the single best, empathetic, open-ended question to ask the user.")
        ])
        
        chain = prompt | self.structured_llm_plan # Assume self.structured_llm_plan is defined in __init__

        # --- 3. The LLM Call with a Robust Fallback ---
        fallback_question = "Thank you for sharing that. Could you tell me a bit more about a specific time you felt this way recently?"

        try:
            plan: QuestionGenerationPlan = chain.invoke({
                "history": formatted_history,
                "definitions": context_definitions
            })
            

            return plan.next_question

        except Exception:
            log.warning("question_generation_failed", exc_info=True)
            return fallback_question
