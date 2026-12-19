<?php

declare(strict_types=1);

namespace App;

use PDO;

/** SQLite store for prediction history (persisted in a Docker volume). */
final class Database
{
    private PDO $pdo;

    public function __construct(string $path)
    {
        $dir = dirname($path);
        if (!is_dir($dir)) {
            mkdir($dir, 0775, true);
        }
        $this->pdo = new PDO('sqlite:' . $path, null, null, [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        ]);
        $this->pdo->exec('PRAGMA journal_mode = WAL');
        $this->migrate();
    }

    public static function fromEnv(): self
    {
        return new self(getenv('DB_PATH') ?: __DIR__ . '/../data/predictions.sqlite');
    }

    private function migrate(): void
    {
        $this->pdo->exec(
            'CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                stage INTEGER NOT NULL,
                prediction TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                refer_to_advisor INTEGER NOT NULL,
                input_json TEXT NOT NULL,
                result_json TEXT NOT NULL
            )'
        );
    }

    public function insert(array $input, array $result): int
    {
        $stmt = $this->pdo->prepare(
            'INSERT INTO predictions (created_at, stage, prediction, risk_level, refer_to_advisor, input_json, result_json)
             VALUES (:created_at, :stage, :prediction, :risk_level, :refer, :input, :result)'
        );
        $stmt->execute([
            ':created_at' => gmdate('c'),
            ':stage' => (int) ($result['stage'] ?? 0),
            ':prediction' => (string) ($result['prediction'] ?? ''),
            ':risk_level' => (string) ($result['risk_level'] ?? ''),
            ':refer' => !empty($result['refer_to_advisor']) ? 1 : 0,
            ':input' => json_encode($input),
            ':result' => json_encode($result),
        ]);

        return (int) $this->pdo->lastInsertId();
    }

    public function list(int $limit, ?string $riskLevel): array
    {
        $sql = 'SELECT * FROM predictions';
        $params = [];
        if ($riskLevel !== null) {
            $sql .= ' WHERE risk_level = :risk';
            $params[':risk'] = $riskLevel;
        }
        $sql .= ' ORDER BY id DESC LIMIT :limit';
        $stmt = $this->pdo->prepare($sql);
        foreach ($params as $k => $v) {
            $stmt->bindValue($k, $v);
        }
        $stmt->bindValue(':limit', $limit, PDO::PARAM_INT);
        $stmt->execute();

        return array_map([$this, 'hydrate'], $stmt->fetchAll());
    }

    public function find(int $id): ?array
    {
        $stmt = $this->pdo->prepare('SELECT * FROM predictions WHERE id = :id');
        $stmt->execute([':id' => $id]);
        $row = $stmt->fetch();

        return $row ? $this->hydrate($row) : null;
    }

    public function delete(int $id): bool
    {
        $stmt = $this->pdo->prepare('DELETE FROM predictions WHERE id = :id');
        $stmt->execute([':id' => $id]);

        return $stmt->rowCount() > 0;
    }

    public function stats(): array
    {
        $total = (int) $this->pdo->query('SELECT COUNT(*) FROM predictions')->fetchColumn();
        $referred = (int) $this->pdo->query('SELECT COUNT(*) FROM predictions WHERE refer_to_advisor = 1')->fetchColumn();
        $byRisk = $this->pdo->query('SELECT risk_level, COUNT(*) AS n FROM predictions GROUP BY risk_level')
            ->fetchAll(PDO::FETCH_KEY_PAIR);
        $byStage = $this->pdo->query('SELECT stage, COUNT(*) AS n FROM predictions GROUP BY stage')
            ->fetchAll(PDO::FETCH_KEY_PAIR);
        $byGrade = $this->pdo->query('SELECT prediction, COUNT(*) AS n FROM predictions GROUP BY prediction')
            ->fetchAll(PDO::FETCH_KEY_PAIR);

        return [
            'total_predictions' => $total,
            'referred_to_advisor' => $referred,
            'referral_rate' => $total > 0 ? round($referred / $total, 4) : 0,
            'by_risk_level' => array_map('intval', $byRisk),
            'by_stage' => array_map('intval', $byStage),
            'by_prediction' => array_map('intval', $byGrade),
        ];
    }

    public function ping(): bool
    {
        return $this->pdo->query('SELECT 1')->fetchColumn() == 1;
    }

    private function hydrate(array $row): array
    {
        return [
            'id' => (int) $row['id'],
            'created_at' => $row['created_at'],
            'stage' => (int) $row['stage'],
            'prediction' => $row['prediction'],
            'risk_level' => $row['risk_level'],
            'refer_to_advisor' => (bool) $row['refer_to_advisor'],
            'input' => json_decode($row['input_json'], true),
            'result' => json_decode($row['result_json'], true),
        ];
    }
}
