<?php

declare(strict_types=1);

namespace App;

use PDO;

final class Database
{
    public const CATALOG_COLUMNS = [
        'H', 'diameter', 'albedo', 'e', 'a', 'q', 'i', 'om', 'w', 'tp', 'moid',
        'sigma_e', 'sigma_q', 'sigma_i', 'sigma_om', 'sigma_w', 'p_pha',
    ];

    public static function connect(string $dsn): PDO
    {
        if (str_starts_with($dsn, 'sqlite:') && $dsn !== 'sqlite::memory:') {
            $dir = dirname(substr($dsn, strlen('sqlite:')));
            if (!is_dir($dir)) {
                mkdir($dir, 0775, true);
            }
        }
        $pdo = new PDO($dsn, null, null, [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        ]);
        if (str_starts_with($dsn, 'sqlite:')) {
            $pdo->exec('PRAGMA foreign_keys = ON');
            $pdo->exec('PRAGMA busy_timeout = 5000');
        }
        return $pdo;
    }

    public static function migrate(PDO $pdo): void
    {
        $pdo->exec(<<<'SQL'
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS auth_tokens (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS asteroids (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                spk_ref TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                neo INTEGER NOT NULL,
                pha INTEGER NOT NULL,
                orbit_class TEXT,
                H REAL, diameter REAL, albedo REAL,
                e REAL, a REAL, q REAL, i REAL, om REAL, w REAL, tp REAL, moid REAL,
                sigma_e REAL, sigma_q REAL, sigma_i REAL, sigma_om REAL, sigma_w REAL,
                p_pha REAL,
                fragile INTEGER NOT NULL DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS idx_asteroids_name ON asteroids(name);
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                asteroid_id INTEGER REFERENCES asteroids(id),
                mode TEXT NOT NULL,
                input_json TEXT NOT NULL,
                decision TEXT NOT NULL,
                hazardous_score REAL NOT NULL,
                prediction_set TEXT NOT NULL,
                model_version TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_predictions_user ON predictions(user_id);
            SQL);
    }

    /**
     * Load the research catalogue (dataset/catalog_seed.csv) once.
     * Returns the number of inserted rows (0 when already seeded).
     */
    public static function seedCatalog(PDO $pdo, string $csvPath): int
    {
        $stmt0 = $pdo->query('SELECT COUNT(*) FROM asteroids');
        $count = $stmt0 === false ? 0 : (int) $stmt0->fetchColumn();
        if ($count > 0 || !is_readable($csvPath)) {
            return 0;
        }
        $fh = fopen($csvPath, 'rb');
        if ($fh === false) {
            return 0;
        }
        $header = fgetcsv($fh, escape: '\\');
        if ($header === false) {
            fclose($fh);
            return 0;
        }
        $header = array_map(static fn ($h) => (string) $h, $header);
        $cols = array_merge(['spk_ref', 'name', 'neo', 'pha', 'orbit_class', 'fragile'], self::CATALOG_COLUMNS);
        $stmt = $pdo->prepare(sprintf(
            'INSERT OR IGNORE INTO asteroids (%s) VALUES (%s)',
            implode(',', $cols),
            implode(',', array_fill(0, count($cols), '?'))
        ));
        $inserted = 0;
        $pdo->beginTransaction();
        while (($row = fgetcsv($fh, escape: '\\')) !== false) {
            if (count($row) !== count($header)) {
                continue;
            }
            $r = array_combine($header, array_map(static fn ($v) => $v === null ? '' : (string) $v, $row));
            $values = [
                $r['id'] ?? '',
                trim($r['full_name'] ?? ''),
                ($r['neo'] ?? 'N') === 'Y' ? 1 : 0,
                ($r['pha'] ?? 'N') === 'Y' ? 1 : 0,
                ($r['class'] ?? '') !== '' ? $r['class'] : null,
                in_array(strtolower($r['fragile'] ?? ''), ['true', '1'], true) ? 1 : 0,
            ];
            foreach (self::CATALOG_COLUMNS as $c) {
                $v = $r[$c] ?? '';
                $values[] = is_numeric($v) ? (float) $v : null;
            }
            $stmt->execute($values);
            $inserted += $stmt->rowCount();
        }
        $pdo->commit();
        fclose($fh);
        return $inserted;
    }
}
