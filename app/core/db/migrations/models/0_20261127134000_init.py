from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        CREATE TABLE IF NOT EXISTS `aerich` (
    `id` INT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `version` VARCHAR(255) NOT NULL,
    `app` VARCHAR(100) NOT NULL,
    `content` JSON NOT NULL
) CHARACTER SET utf8mb4;
CREATE TABLE IF NOT EXISTS `users` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `email` VARCHAR(100) NOT NULL UNIQUE,
    `hashed_password` VARCHAR(128) NOT NULL,
    `nickname` VARCHAR(20) NOT NULL,
    `height_cm` DECIMAL(5,1),
    `is_active` BOOL NOT NULL DEFAULT 1,
    `is_admin` BOOL NOT NULL DEFAULT 0,
    `failed_login_count` SMALLINT NOT NULL DEFAULT 0,
    `locked_until` DATETIME(6),
    `last_login` DATETIME(6),
    `terms_agreed_at` DATETIME(6) NOT NULL,
    `health_data_agreed_at` DATETIME(6) NOT NULL,
    `model_training_agreed_at` DATETIME(6)
) CHARACTER SET utf8mb4 COMMENT='REQ-USER-001~008. 가입 입력은 이메일·비밀번호·닉네임·동의만. 탈퇴 = 행 DELETE(하드 삭제)';
CREATE TABLE IF NOT EXISTS `refresh_tokens` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `jti` VARCHAR(64) NOT NULL UNIQUE,
    `expires_at` DATETIME(6) NOT NULL,
    `revoked_at` DATETIME(6),
    `user_id` BIGINT NOT NULL,
    CONSTRAINT `fk_refresh__users_1c3fe0a4` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COMMENT='REQ-USER-003·004. 로그아웃하면 revoked_at 기록';
CREATE TABLE IF NOT EXISTS `user_goals` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `disease` VARCHAR(12) NOT NULL COMMENT 'DIABETES: DIABETES\nHYPERTENSION: HYPERTENSION',
    `target_level` VARCHAR(6) NOT NULL COMMENT 'LOW: LOW\nMEDIUM: MEDIUM',
    `user_id` BIGINT NOT NULL,
    UNIQUE KEY `uid_user_goals_user_id_3042c0` (`user_id`, `disease`),
    CONSTRAINT `fk_user_goa_users_0d5a63b7` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COMMENT='REQ-PRED-007 질환별 목표 위험 단계 1개(덮어쓰기)';
CREATE TABLE IF NOT EXISTS `model_versions` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `disease` VARCHAR(12) NOT NULL COMMENT 'DIABETES: DIABETES\nHYPERTENSION: HYPERTENSION',
    `version` VARCHAR(20) NOT NULL,
    `algorithm` VARCHAR(20) NOT NULL,
    `status` VARCHAR(8) NOT NULL COMMENT 'TRAINING: TRAINING\nREADY: READY\nACTIVE: ACTIVE\nRETIRED: RETIRED\nFAILED: FAILED',
    `active_flag` SMALLINT,
    `metric_split` VARCHAR(5) NOT NULL DEFAULT 'TEST',
    `auc` DECIMAL(5,4),
    `f1` DECIMAL(5,4),
    `recall` DECIMAL(5,4),
    `precision_score` DECIMAL(5,4),
    `train_rows` INT,
    `valid_rows` INT,
    `test_rows` INT,
    `random_seed` INT NOT NULL DEFAULT 42,
    `hyperparams` JSON,
    `level_thresholds` JSON,
    `feedback_cutoff_id` BIGINT,
    `feedback_rows` INT DEFAULT 0,
    `artifact_path` VARCHAR(255),
    `error_message` LONGTEXT,
    `trained_at` DATETIME(6),
    `baseline_model_id` BIGINT,
    UNIQUE KEY `uid_model_versi_disease_13c5af` (`disease`, `version`),
    UNIQUE KEY `uid_model_versi_disease_a4d7db` (`disease`, `active_flag`),
    CONSTRAINT `fk_model_ve_model_ve_3bdb01c4` FOREIGN KEY (`baseline_model_id`) REFERENCES `model_versions` (`id`) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COMMENT='REQ-FDBK-003·004, NFR-AI-001·002. 새 모델이 baseline보다 좋을 때만 ACTIVE';
CREATE TABLE IF NOT EXISTS `surveys` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `survey_type` VARCHAR(7) NOT NULL COMMENT 'INITIAL: INITIAL\nWEEKLY: WEEKLY',
    `concern` VARCHAR(12) COMMENT 'DIABETES: DIABETES\nHYPERTENSION: HYPERTENSION\nBOTH: BOTH\nUNKNOWN: UNKNOWN',
    `height_cm` DECIMAL(5,1) NOT NULL,
    `weight_kg` DECIMAL(5,1) NOT NULL,
    `bmi` DECIMAL(4,1) NOT NULL,
    `high_bp` BOOL NOT NULL,
    `high_chol` BOOL NOT NULL,
    `chol_check` BOOL NOT NULL,
    `smoker` BOOL NOT NULL,
    `stroke` BOOL NOT NULL,
    `heart_disease` BOOL NOT NULL,
    `phys_activity` BOOL NOT NULL,
    `fruits` BOOL NOT NULL,
    `veggies` BOOL NOT NULL,
    `hvy_alcohol` BOOL NOT NULL,
    `any_healthcare` BOOL,
    `no_doc_cost` BOOL,
    `gen_hlth` SMALLINT NOT NULL,
    `ment_hlth` SMALLINT NOT NULL,
    `phys_hlth` SMALLINT NOT NULL,
    `diff_walk` BOOL NOT NULL,
    `sex` VARCHAR(6) NOT NULL COMMENT 'MALE: MALE\nFEMALE: FEMALE',
    `age_group` SMALLINT NOT NULL,
    `education` SMALLINT,
    `income` SMALLINT,
    `bp_managed` BOOL,
    `diabetes_diagnosed` BOOL NOT NULL DEFAULT 0,
    `input_hash` VARCHAR(64) NOT NULL,
    `user_id` BIGINT NOT NULL,
    CONSTRAINT `fk_surveys_users_b05fd15a` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
    KEY `idx_surveys_input_h_0b5387` (`input_hash`),
    KEY `idx_surveys_user_id_4a0129` (`user_id`, `created_at`)
) CHARACTER SET utf8mb4 COMMENT='REQ-SRVY-001~006. CDC 21개 특성과 1:1 매핑(설문 시점 스냅샷)';
CREATE TABLE IF NOT EXISTS `predictions` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `status` VARCHAR(10) NOT NULL COMMENT 'PENDING: PENDING\nPROCESSING: PROCESSING\nDONE: DONE\nFAILED: FAILED',
    `stream_message_id` VARCHAR(40),
    `lifestyle_type` VARCHAR(30),
    `projection` JSON,
    `processing_ms` INT,
    `error_message` VARCHAR(255),
    `completed_at` DATETIME(6),
    `user_id` BIGINT NOT NULL,
    `survey_id` BIGINT NOT NULL UNIQUE,
    CONSTRAINT `fk_predicti_users_c40a7422` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_predicti_surveys_f6196409` FOREIGN KEY (`survey_id`) REFERENCES `surveys` (`id`) ON DELETE CASCADE,
    KEY `idx_predictions_user_id_a2c40b` (`user_id`, `created_at`)
) CHARACTER SET utf8mb4 COMMENT='REQ-PRED-001·002·005. FastAPI가 PENDING 생성 → AI 워커가 질환별 결과 저장 후 DONE';
CREATE TABLE IF NOT EXISTS `prediction_feedbacks` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `similarity` VARCHAR(9) NOT NULL COMMENT 'SIMILAR: SIMILAR\nDIFFERENT: DIFFERENT\nUNKNOWN: UNKNOWN',
    `diagnosed_diabetes` BOOL,
    `diagnosed_hypertension` BOOL,
    `user_id` BIGINT NOT NULL,
    `prediction_id` BIGINT NOT NULL UNIQUE,
    CONSTRAINT `fk_predicti_users_7952afa0` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_predicti_predicti_29ddd465` FOREIGN KEY (`prediction_id`) REFERENCES `predictions` (`id`) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COMMENT='REQ-FDBK-002·003 피드백 → 저장 → 재학습';
CREATE TABLE IF NOT EXISTS `prediction_results` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `disease` VARCHAR(12) NOT NULL COMMENT 'DIABETES: DIABETES\nHYPERTENSION: HYPERTENSION',
    `risk` DECIMAL(5,2),
    `level` VARCHAR(9) NOT NULL COMMENT 'LOW: LOW\nMEDIUM: MEDIUM\nHIGH: HIGH\nDIAGNOSED: DIAGNOSED',
    `top_factors` JSON,
    `model_version_id` BIGINT NOT NULL,
    `prediction_id` BIGINT NOT NULL,
    UNIQUE KEY `uid_prediction__predict_219264` (`prediction_id`, `disease`),
    CONSTRAINT `fk_predicti_model_ve_e43f6427` FOREIGN KEY (`model_version_id`) REFERENCES `model_versions` (`id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_predicti_predicti_a93ee0b1` FOREIGN KEY (`prediction_id`) REFERENCES `predictions` (`id`) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COMMENT='REQ-PRED-003·004. 질환별 결과(질환이 늘어도 행만 추가)';
CREATE TABLE IF NOT EXISTS `badges` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `code` VARCHAR(20) NOT NULL UNIQUE,
    `name` VARCHAR(30) NOT NULL,
    `streak_days` INT NOT NULL
) CHARACTER SET utf8mb4 COMMENT='REQ-CHAL-005 배지 마스터';
CREATE TABLE IF NOT EXISTS `challenges` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `title` VARCHAR(50) NOT NULL,
    `category` VARCHAR(8) NOT NULL COMMENT 'WALK: WALK\nWATER: WATER\nEXERCISE: EXERCISE\nDIET: DIET\nSLEEP: SLEEP\nQUIT: QUIT',
    `description` VARCHAR(255),
    `goal_type` VARCHAR(6) NOT NULL COMMENT 'CHECK: CHECK\nNUMBER: NUMBER',
    `target_value` INT,
    `unit` VARCHAR(10),
    `frequency_per_week` SMALLINT NOT NULL DEFAULT 7,
    `related_factor` VARCHAR(30),
    `log_field` VARCHAR(12),
    `is_active` BOOL NOT NULL DEFAULT 1
) CHARACTER SET utf8mb4 COMMENT='REQ-CHAL-001·002 챌린지 마스터(삭제하지 않고 is_active로 숨김)';
CREATE TABLE IF NOT EXISTS `daily_logs` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `log_date` DATE NOT NULL,
    `steps` INT,
    `water_cups` SMALLINT,
    `exercise_min` SMALLINT,
    `diet_light` VARCHAR(6) COMMENT 'GREEN: GREEN\nYELLOW: YELLOW\nRED: RED',
    `user_id` BIGINT NOT NULL,
    UNIQUE KEY `uid_daily_logs_user_id_fb0ed4` (`user_id`, `log_date`),
    CONSTRAINT `fk_daily_lo_users_f73bf0ed` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COMMENT='REQ-LOG-001·002, REQ-DASH-002. 최근 7일까지 수정';
CREATE TABLE IF NOT EXISTS `user_challenges` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `source` VARCHAR(11) NOT NULL COMMENT 'RECOMMENDED: RECOMMENDED\nMANUAL: MANUAL',
    `status` VARCHAR(9) NOT NULL COMMENT 'ACTIVE: ACTIVE\nQUIT: QUIT\nCOMPLETED: COMPLETED',
    `active_flag` SMALLINT,
    `current_streak` INT NOT NULL DEFAULT 0,
    `best_streak` INT NOT NULL DEFAULT 0,
    `last_achieved_date` DATE,
    `started_at` DATETIME(6) NOT NULL,
    `ended_at` DATETIME(6),
    `challenge_id` BIGINT NOT NULL,
    `user_id` BIGINT NOT NULL,
    UNIQUE KEY `uid_user_challe_user_id_bb5693` (`user_id`, `challenge_id`, `active_flag`),
    CONSTRAINT `fk_user_cha_challeng_1f41b58d` FOREIGN KEY (`challenge_id`) REFERENCES `challenges` (`id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_user_cha_users_efa1c2d1` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
    KEY `idx_user_challe_user_id_1d8bec` (`user_id`, `status`)
) CHARACTER SET utf8mb4 COMMENT='REQ-CHAL-002·004·005·006. 66일을 채우면 COMPLETED, QUIT한 챌린지는 새 행으로 다시 참여';
CREATE TABLE IF NOT EXISTS `challenge_checkins` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `checkin_date` DATE NOT NULL,
    `value` INT,
    `is_achieved` BOOL NOT NULL,
    `daily_log_id` BIGINT,
    `user_challenge_id` BIGINT NOT NULL,
    UNIQUE KEY `uid_challenge_c_user_ch_16e315` (`user_challenge_id`, `checkin_date`),
    CONSTRAINT `fk_challeng_daily_lo_bd7fc582` FOREIGN KEY (`daily_log_id`) REFERENCES `daily_logs` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_challeng_user_cha_651df2d5` FOREIGN KEY (`user_challenge_id`) REFERENCES `user_challenges` (`id`) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COMMENT='REQ-CHAL-003. 직접 인증은 오늘(KST)만, 하루 1회';
CREATE TABLE IF NOT EXISTS `user_badges` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `earned_at` DATETIME(6) NOT NULL,
    `badge_id` BIGINT NOT NULL,
    `user_id` BIGINT NOT NULL,
    `user_challenge_id` BIGINT NOT NULL,
    UNIQUE KEY `uid_user_badges_user_ch_414352` (`user_challenge_id`, `badge_id`),
    CONSTRAINT `fk_user_bad_badges_117d2f2f` FOREIGN KEY (`badge_id`) REFERENCES `badges` (`id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_user_bad_users_536595c6` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_user_bad_user_cha_e64688c1` FOREIGN KEY (`user_challenge_id`) REFERENCES `user_challenges` (`id`) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COMMENT='REQ-CHAL-005, REQ-DASH-003';
CREATE TABLE IF NOT EXISTS `recommendations` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `rec_date` DATE NOT NULL,
    `items` JSON NOT NULL,
    `llm_model` VARCHAR(40),
    `prompt_version` VARCHAR(20),
    `is_fallback` BOOL NOT NULL DEFAULT 0,
    `input_tokens` INT,
    `output_tokens` INT,
    `latency_ms` INT,
    `user_id` BIGINT NOT NULL,
    UNIQUE KEY `uid_recommendat_user_id_4d3fa7` (`user_id`, `rec_date`),
    CONSTRAINT `fk_recommen_users_c1b33b7a` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COMMENT='REQ-RECO-001~003 (선택 기능: LLM 예방행동 추천). 하루 1회 생성 후 캐시';
CREATE TABLE IF NOT EXISTS `recommendation_feedbacks` (
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `id` BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    `item_index` SMALLINT NOT NULL,
    `rating` VARCHAR(7) NOT NULL COMMENT 'LIKE: LIKE\nDISLIKE: DISLIKE',
    `recommendation_id` BIGINT NOT NULL,
    `user_id` BIGINT NOT NULL,
    UNIQUE KEY `uid_recommendat_recomme_55b59f` (`recommendation_id`, `item_index`, `user_id`),
    CONSTRAINT `fk_recommen_recommen_c77db237` FOREIGN KEY (`recommendation_id`) REFERENCES `recommendations` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_recommen_users_54bdf232` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COMMENT='REQ-FDBK-001';"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        """


MODELS_STATE = (
    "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"
)
