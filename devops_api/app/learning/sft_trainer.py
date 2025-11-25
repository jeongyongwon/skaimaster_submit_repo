
import json
import logging
from typing import List, Dict, Any

from app.storage.postgres.repositories.feedback_repository import get_high_rated_solutions
from app.storage.postgres.repositories.cicd_log_repository import get_cicd_monitoring_log_by_id
from app.storage.postgres.repositories.app_log_repository import get_application_monitoring_log_by_id
from app.clients.azure_openai import azure_openai_client

logger = logging.getLogger(__name__)

def prepare_sft_dataset() -> List[Dict[str, Any]]:
    """
    'helpful' 피드백을 기반으로 SFT 데이터셋을 준비합니다.
    """
    # 1. 'helpful' 피드백이 있는 로그 조회
    helpful_solutions = get_high_rated_solutions(min_helpful_count=1, days=365, limit=1000)
    if not helpful_solutions:
        logger.warning("No helpful feedback found to create a dataset.")
        return []

    # 2. SFT 데이터셋 준비
    sft_dataset = []
    system_prompt = "You are an expert DevOps engineer. Analyze the error log and provide a concrete solution."

    for solution_info in helpful_solutions:
        log_id = solution_info['log_id']
        log_type = solution_info['log_type']

        log_data = None
        if log_type == 'cicd':
            log_data = get_cicd_monitoring_log_by_id(log_id)
        elif log_type == 'application':
            log_data = get_application_monitoring_log_by_id(log_id)

        if not log_data:
            continue
            
        user_prompt = log_data.get('log_content') or log_data.get('error_log', '')
        source_code = log_data.get('source_code_context')
        if source_code:
            user_prompt += f"\n\n--- Source Code Context---\n{source_code}"

        assistant_output = log_data.get('suggested_solution')

        if not user_prompt or not assistant_output:
            continue

        sft_dataset.append({
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
                {"role": "assistant", "content": assistant_output},
            ]
        })
    
    logger.info(f"Prepared {len(sft_dataset)} entries for SFT dataset.")
    return sft_dataset

def run_sft_training_pipeline():
    """
    SFT 파인 튜닝 파이프라인을 실행합니다.
    1. 데이터셋 준비
    2. JSONL 파일로 저장
    3. Azure에 파일 업로드
    4. 파인 튜닝 작업 시작
    """
    try:
        # 1. 데이터셋 준비
        sft_dataset = prepare_sft_dataset()
        if not sft_dataset:
            logger.info("SFT training pipeline skipped as there is no data.")
            return

        # 2. JSONL 파일로 저장
        file_path = "/tmp/sft_training_data.jsonl"
        with open(file_path, "w", encoding="utf-8") as f:
            for entry in sft_dataset:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        
        logger.info(f"SFT dataset saved to {file_path}")

        # 3. Azure에 파일 업로드
        with open(file_path, "rb") as f:
            uploaded_file = azure_openai_client.files.create(
                file=f,
                purpose="fine-tune"
            )
        logger.info(f"File uploaded to Azure, ID: {uploaded_file.id}")

        # 4. 파인 튜닝 작업 시작
        fine_tuning_job = azure_openai_client.fine_tuning.jobs.create(
            training_file=uploaded_file.id,
            model="gpt-3.5-turbo-1106",
            hyperparameters={
                "n_epochs": 3,
            }
        )
        logger.info(f"Fine-tuning job created: {fine_tuning_job.id}. Status: {fine_tuning_job.status}")

    except Exception as e:
        logger.error(f"Error during SFT training pipeline: {e}", exc_info=True)

