<?php

declare(strict_types=1);

namespace App\Controller;

use App\Http\HttpException;
use App\Http\Request;
use App\Http\Response;
use App\Service\FeatureValidator;
use App\Service\MlClientInterface;
use PDO;

/**
 * Prediction "orders": a signed-in user submits features, PHP validates them,
 * asks the ML microservice, stores the result and returns the record.
 */
final class PredictionController
{
    public function __construct(private readonly PDO $pdo, private readonly MlClientInterface $ml)
    {
    }

    /**
     * @param array<string, mixed> $user
     * @param array<string, string> $params
     */
    public function create(Request $request, array $params, array $user): Response
    {
        $body = $request->json();
        $asteroidId = null;
        if (isset($body['asteroid_id'])) {
            if (!is_int($body['asteroid_id'])) {
                throw new HttpException(422, 'Validation failed', ['asteroid_id' => 'must be an integer']);
            }
            $check = $this->pdo->prepare('SELECT 1 FROM asteroids WHERE id = ?');
            $check->execute([$body['asteroid_id']]);
            if ($check->fetchColumn() === false) {
                throw new HttpException(404, 'Asteroid not found');
            }
            $asteroidId = $body['asteroid_id'];
        }
        $features = FeatureValidator::validate($body);
        $result = $this->ml->predict($features);

        foreach (['decision', 'hazardous_score', 'prediction_set'] as $k) {
            if (!array_key_exists($k, $result)) {
                throw new HttpException(502, 'ML service response is missing ' . $k);
            }
        }
        $score = $result['hazardous_score'];
        $set = $result['prediction_set'];
        $stmt = $this->pdo->prepare(
            'INSERT INTO predictions (user_id, asteroid_id, mode, input_json, decision, hazardous_score,
             prediction_set, model_version, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)'
        );
        $stmt->execute([
            $user['id'],
            $asteroidId,
            $features['mode'],
            json_encode($features, JSON_PRESERVE_ZERO_FRACTION),
            is_string($result['decision']) ? $result['decision'] : 'UNKNOWN',
            is_numeric($score) ? (float) $score : 0.0,
            json_encode(is_array($set) ? $set : []),
            is_string($result['model_version'] ?? null) ? $result['model_version'] : 'unknown',
            gmdate('c'),
        ]);
        $record = $this->find((int) $this->pdo->lastInsertId(), (int) $user['id']);
        $record['guarantee'] = $result['guarantee'] ?? null;
        $record['disclaimer'] = $result['disclaimer'] ?? null;

        return Response::json(['data' => $record], 201);
    }

    /**
     * @param array<string, mixed> $user
     * @param array<string, string> $params
     */
    public function index(Request $request, array $params, array $user): Response
    {
        $limit = $request->queryInt('limit', 20, 1, 100);
        $stmt = $this->pdo->prepare('SELECT * FROM predictions WHERE user_id = ? ORDER BY id DESC LIMIT ?');
        $stmt->bindValue(1, $user['id'], PDO::PARAM_INT);
        $stmt->bindValue(2, $limit, PDO::PARAM_INT);
        $stmt->execute();
        return Response::json(['data' => array_map([self::class, 'shape'], $stmt->fetchAll())]);
    }

    /**
     * @param array<string, mixed> $user
     * @param array<string, string> $params
     */
    public function show(Request $request, array $params, array $user): Response
    {
        return Response::json(['data' => $this->find((int) $params['id'], (int) $user['id'])]);
    }

    /**
     * @return array<string, mixed>
     */
    private function find(int $id, int $userId): array
    {
        $stmt = $this->pdo->prepare('SELECT * FROM predictions WHERE id = ? AND user_id = ?');
        $stmt->execute([$id, $userId]);
        $row = $stmt->fetch();
        if (!is_array($row)) {
            throw new HttpException(404, 'Prediction not found');
        }
        return self::shape($row);
    }

    /**
     * @param array<mixed> $r
     * @return array<string, mixed>
     */
    public static function shape(array $r): array
    {
        return [
            'id' => (int) $r['id'],
            'asteroid_id' => $r['asteroid_id'] === null ? null : (int) $r['asteroid_id'],
            'mode' => (string) $r['mode'],
            'input' => json_decode((string) $r['input_json'], true),
            'decision' => (string) $r['decision'],
            'hazardous_score' => (float) $r['hazardous_score'],
            'prediction_set' => json_decode((string) $r['prediction_set'], true),
            'model_version' => (string) $r['model_version'],
            'created_at' => (string) $r['created_at'],
        ];
    }
}
