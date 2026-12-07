from app.services.schemas import SessionData, FinalReport
import structlog
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from core_logic.LLM.llm_endpoint import llm

log = structlog.get_logger()


class FinalReportService:
    def __init__(self):
        try:
            self.llm = llm
            self.parser = StrOutputParser() 
        except Exception:
            self.llm = None
            log.error("report_llm_init_failed", exc_info=True)

    # --- Single, Focused LLM Call ---
    def _generate_section(self, prompt_template: ChatPromptTemplate, context: dict) -> str:
        if not self.llm:
            return "Content could not be generated at this time."
        try:
            chain = prompt_template | self.llm | self.parser
            return chain.invoke(context)
        except Exception:
            log.warning("report_section_failed", exc_info=True)
            return f"Error generating content for this section."

    # --- Private Method for Section 1: The Opening ---
    def _generate_opening(self, transcript: str) -> str:
        prompt = ChatPromptTemplate.from_template(
            "You are an empathetic AI psychologist. Your task is to write a warm, validating opening paragraph for a user's assessment report. "
            "Directly reference specific feelings and challenges the user mentioned in the conversation transcript to make them feel heard. "
            "Do not analyze or give results, just provide an empathetic summary of their expressed feelings. Write at least 3-4 sentences.\n\n"
            "---CONVERSATION TRANSCRIPT---\n{transcript}\n\n"
            "---EMPATHETIC OPENING PARAGRAPH---"
        )
        return self._generate_section(prompt, {"transcript": transcript})

    # --- Private Method for Section 2: The Findings ---
    def _generate_findings(self, test_name: str, score: float, interpretation: str) -> str:
        prompt = ChatPromptTemplate.from_template(
            "You are a clinical assistant. Your task is to explain assessment results in a clear, factual, and non-alarming way. "
            "Write a paragraph of at least 3 sentences that includes the full test name, the numerical score, and what the clinical interpretation means in simple terms. "
            "Frame the result as a confirmation of the user's experience, not a label.\n\n"
            "---ASSESSMENT DATA---\nTest: {test_name}\nScore: {score}\nInterpretation: {interpretation}\n\n"
            "---FACTUAL FINDINGS PARAGRAPH---"
        )
        return self._generate_section(prompt, {"test_name": test_name, "score": score, "interpretation": interpretation})

    # --- Private Method for Section 3: The Next Steps ---
    def _generate_steps(self, transcript: str, interpretation: str) -> str:
        prompt = ChatPromptTemplate.from_template(
            "You are a helpful AI guide. Your task is to suggest 2-3 safe, general, and actionable next steps for a user. "
            "Write a paragraph beginning with 'Here are a few gentle suggestions...'. The steps should be relevant to the user's interpretation and the problems they mentioned in the transcript (e.g., if they mentioned sleep, suggest sleep hygiene). "
            "Use encouraging, non-commanding language. Write at least 3-4 sentences.\n\n"
            "---CONTEXT---\nInterpretation: {interpretation}\nTranscript Snippets: {transcript}\n\n"
            "---RECOMMENDED STEPS PARAGRAPH---"
        )
        return self._generate_section(prompt, {"interpretation": interpretation, "transcript": transcript})

    # --- The Main Public Method that Orchestrates the Chain ---
    def generate_final_report(self, session_data: SessionData) -> FinalReport:
        log.info("report_generation_started", session_id=session_data.session_id)
        
        # --- 1. Assemble Context (Same as before) ---
        transcript = "\n".join(f"{turn.role}: {turn.content}" for turn in session_data.conversation_history)
        report_data = session_data.assessment_data

        # --- 2. Run the Generation Chain, Step-by-Step ---
        opening = self._generate_opening(transcript)
        
        findings = self._generate_findings(report_data.test_name, report_data.final_score, report_data.interpretation)
        
        steps = self._generate_steps(transcript, report_data.interpretation)
        
        
        # --- 3. Assemble the Final, Simple Report Object ---
        return FinalReport(
            opening_summary=opening,
            assessment_findings=findings,
            recommended_steps=steps
            # The disclaimer will use the Pydantic default value
        )
