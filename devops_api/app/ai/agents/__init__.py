"""
Multi-Agent System for AI-Powered DevOps Analysis

Phase 2: 언어별 전문가 시스템 (Language-Specific Expert System)
- Error Classifier Agent: 언어/프레임워크 감지 및 에러 분류
- Java/Spring Expert Agent: Java 및 Spring Boot 전문 분석
- Python/FastAPI Expert Agent: Python 및 FastAPI 전문 분석
- JS/Express Expert Agent: JavaScript 및 Express 전문 분석
- Git Analyzer Agent: Git 커밋 히스토리 및 변경사항 분석
- Agent Coordinator: 전체 Multi-Agent 워크플로우 조율

Legacy Agents (하위 호환성 유지):
- Orchestrator, Error Diagnosis, Solution Generator
"""

from .base_agent import BaseAgent
from .error_classifier import ErrorClassifierAgent
from .java_spring_expert import JavaSpringExpertAgent
from .python_fastapi_expert import PythonFastAPIExpertAgent
from .js_express_expert import JSExpressExpertAgent
from .git_analyzer import GitAnalyzerAgent
from .coordinator import AgentCoordinator

# Legacy agents (하위 호환성)
from .orchestrator import OrchestratorAgent
from .error_diagnosis import ErrorDiagnosisAgent
from .solution_generator import SolutionGeneratorAgent

__all__ = [
    # Core
    'BaseAgent',
    'AgentCoordinator',
    # New expert system
    'ErrorClassifierAgent',
    'JavaSpringExpertAgent',
    'PythonFastAPIExpertAgent',
    'JSExpressExpertAgent',
    'GitAnalyzerAgent',
    # Legacy (하위 호환성)
    'OrchestratorAgent',
    'ErrorDiagnosisAgent',
    'SolutionGeneratorAgent',
]
