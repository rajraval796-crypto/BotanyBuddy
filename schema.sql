CREATE TABLE IF NOT EXISTS users (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name       VARCHAR(100),
    last_name        VARCHAR(100),
    email            VARCHAR(150) UNIQUE,
    password         VARCHAR(255),
    experience_level VARCHAR(30)
);
CREATE TABLE IF NOT EXISTS plant (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    title           VARCHAR(150),
    scientific_name VARCHAR(200),
    ovr1            TEXT,
    req             TEXT,
    image           VARCHAR(200),
    "min"           VARCHAR(50)
);
CREATE TABLE IF NOT EXISTS user_plants (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id          INTEGER      NOT NULL,
    nickname         VARCHAR(100) NOT NULL,
    plant_title      VARCHAR(150) NULL,
    water_every_days INTEGER      NOT NULL DEFAULT 7,
    last_watered     DATE         NOT NULL,
    location_type    VARCHAR(10)  NOT NULL DEFAULT 'indoor',
    smart_interval   INTEGER      NOT NULL DEFAULT 1,
    photo            VARCHAR(200) NULL,
    share_token      CHAR(16)     NULL,
    created_at       TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_user ON user_plants (user_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_plant_token ON user_plants (share_token);
CREATE TABLE IF NOT EXISTS user_settings (
    user_id            INTEGER PRIMARY KEY,
    city               VARCHAR(120) NULL,
    latitude           DECIMAL(9,6) NULL,
    longitude          DECIMAL(9,6) NULL,
    email_reminders    INTEGER      NOT NULL DEFAULT 0,
    last_reminder_date DATE         NULL,
    garden_public      INTEGER      NOT NULL DEFAULT 0,
    share_token        CHAR(16)     NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_garden_token ON user_settings (share_token);
CREATE TABLE IF NOT EXISTS care_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER     NOT NULL,
    plant_id   INTEGER     NOT NULL REFERENCES user_plants(id) ON DELETE CASCADE,
    care_type  VARCHAR(12) NOT NULL DEFAULT 'water',
    done_on    DATE        NOT NULL,
    created_at TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_user_day ON care_log (user_id, done_on);
CREATE INDEX IF NOT EXISTS idx_log_plant ON care_log (plant_id);
CREATE TABLE IF NOT EXISTS care_schedule (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    plant_id   INTEGER     NOT NULL REFERENCES user_plants(id) ON DELETE CASCADE,
    care_type  VARCHAR(12) NOT NULL,
    every_days INTEGER     NOT NULL,
    last_done  DATE        NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_plant_type ON care_schedule (plant_id, care_type);
CREATE TABLE IF NOT EXISTS plant_journal (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    plant_id   INTEGER      NOT NULL REFERENCES user_plants(id) ON DELETE CASCADE,
    user_id    INTEGER      NOT NULL,
    note       TEXT         NULL,
    photo      VARCHAR(200) NULL,
    created_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_journal_plant ON plant_journal (plant_id);
CREATE TABLE IF NOT EXISTS contact_messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER      NULL,
    name       VARCHAR(120) NOT NULL,
    email      VARCHAR(150) NOT NULL,
    message    TEXT         NOT NULL,
    is_read    INTEGER      NOT NULL DEFAULT 0,
    created_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS garden_likes (
    owner_id   INTEGER   NOT NULL,
    liker_id   INTEGER   NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (owner_id, liker_id)
);
CREATE TABLE IF NOT EXISTS garden_comments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id    INTEGER      NOT NULL,
    author_id   INTEGER      NOT NULL,
    author_name VARCHAR(100) NOT NULL,
    body        VARCHAR(500) NOT NULL,
    created_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_owner ON garden_comments (owner_id);
