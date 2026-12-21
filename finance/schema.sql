CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
    opening INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
);

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE,
    kind TEXT NOT NULL CHECK (kind IN ('income', 'expense')),
    UNIQUE (name, kind),
    UNIQUE (id, kind)
);

CREATE TABLE IF NOT EXISTS operations (
    id INTEGER PRIMARY KEY,
    day TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('income', 'expense', 'transfer')),
    amount INTEGER NOT NULL CHECK (amount > 0),
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    category_id INTEGER,
    destination_id INTEGER REFERENCES accounts(id),
    note TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (category_id, kind) REFERENCES categories(id, kind),
    CHECK (
        (kind = 'transfer' AND category_id IS NULL AND destination_id IS NOT NULL AND destination_id <> account_id)
        OR
        (kind IN ('income', 'expense') AND category_id IS NOT NULL AND destination_id IS NULL)
    )
);

CREATE TABLE IF NOT EXISTS goals (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    target INTEGER NOT NULL CHECK (target > 0),
    saved INTEGER NOT NULL CHECK (saved >= 0),
    deadline TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS demo_versions (
    version INTEGER PRIMARY KEY
);

CREATE INDEX IF NOT EXISTS operations_day ON operations(day);
CREATE INDEX IF NOT EXISTS operations_account ON operations(account_id);
CREATE INDEX IF NOT EXISTS operations_destination ON operations(destination_id);
CREATE INDEX IF NOT EXISTS operations_category ON operations(category_id);
