-- Flask-SQLAlchemy creates these tables automatically on first start.
-- This file documents the intended PostgreSQL schema.
CREATE TABLE IF NOT EXISTS game (
    id BIGSERIAL PRIMARY KEY,
    title VARCHAR(120) NOT NULL,
    budget VARCHAR(80),
    event_date DATE,
    admin_token_hash VARCHAR(64) NOT NULL UNIQUE,
    is_drawn BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS participant (
    id BIGSERIAL PRIMARY KEY,
    game_id BIGINT NOT NULL REFERENCES game(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    wish TEXT,
    access_token_hash VARCHAR(64) NOT NULL UNIQUE,
    assigned_to_id BIGINT REFERENCES participant(id),
    CONSTRAINT uq_participant_name_per_game UNIQUE(game_id, name)
);

CREATE TABLE IF NOT EXISTS exclusion (
    id BIGSERIAL PRIMARY KEY,
    game_id BIGINT NOT NULL REFERENCES game(id) ON DELETE CASCADE,
    giver_name VARCHAR(100) NOT NULL,
    receiver_name VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS fixed_assignment (
    id BIGSERIAL PRIMARY KEY,
    game_id BIGINT NOT NULL REFERENCES game(id) ON DELETE CASCADE,
    giver_name VARCHAR(100) NOT NULL,
    receiver_name VARCHAR(100) NOT NULL
);
