<?php

declare(strict_types=1);

namespace App\Controller;

use App\Http\HttpException;
use App\Http\Request;
use App\Http\Response;
use App\Service\MlClientInterface;
use PDO;

final class AsteroidController
{
    public function __construct(private readonly PDO $pdo, private readonly MlClientInterface $ml)
    {
    }

    /**
     * GET /api/asteroids?search=&status=fragile|pha|neo&page=&limit=
     *
     * @param array<string, string> $params
     */
    public function index(Request $request, array $params): Response
    {
        $limit = $request->queryInt('limit', 20, 1, 100);
        $page = $request->queryInt('page', 1, 1, 100000);
        $where = [];
        $args = [];
        $search = trim($request->query['search'] ?? '');
        if ($search !== '') {
            $where[] = 'name LIKE ?';
            $args[] = '%' . $search . '%';
        }
        $status = $request->query['status'] ?? '';
        $filters = ['fragile' => 'fragile = 1', 'pha' => 'pha = 1', 'neo' => 'neo = 1', 'stable' => 'fragile = 0'];
        if ($status !== '') {
            if (!isset($filters[$status])) {
                throw new HttpException(422, 'status must be one of: ' . implode(', ', array_keys($filters)));
            }
            $where[] = $filters[$status];
        }
        $sqlWhere = $where === [] ? '' : ' WHERE ' . implode(' AND ', $where);
        $count = $this->pdo->prepare('SELECT COUNT(*) FROM asteroids' . $sqlWhere);
        $count->execute($args);
        $total = (int) $count->fetchColumn();

        $stmt = $this->pdo->prepare(
            'SELECT * FROM asteroids' . $sqlWhere . ' ORDER BY fragile DESC, pha DESC, name LIMIT ? OFFSET ?'
        );
        $i = 1;
        foreach ($args as $a) {
            $stmt->bindValue($i++, $a);
        }
        $stmt->bindValue($i++, $limit, PDO::PARAM_INT);
        $stmt->bindValue($i, ($page - 1) * $limit, PDO::PARAM_INT);
        $stmt->execute();
        $rows = array_map([self::class, 'shape'], $stmt->fetchAll());

        return Response::json(['data' => $rows, 'page' => $page, 'limit' => $limit, 'total' => $total]);
    }

    /**
     * @param array<string, string> $params
     */
    public function show(Request $request, array $params): Response
    {
        return Response::json(['data' => $this->find((int) $params['id'])]);
    }

    /**
     * POST /api/asteroids/{id}/stability - run the OULS Monte-Carlo for a catalogue object.
     *
     * @param array<string, string> $params
     */
    public function stability(Request $request, array $params): Response
    {
        $a = $this->find((int) $params['id']);
        $sigmaH = 0.3;
        if (trim($request->rawBody) !== '') {
            $body = $request->json();
            if (isset($body['sigma_H']) && is_numeric($body['sigma_H'])) {
                $sigmaH = max(0.0, min(2.0, (float) $body['sigma_H']));
            }
        }
        $payload = ['sigma_H' => $sigmaH, 'samples' => 1024];
        foreach (['e', 'q', 'i', 'om', 'w', 'H', 'moid', 'sigma_e', 'sigma_q', 'sigma_i', 'sigma_om', 'sigma_w'] as $k) {
            $payload[$k] = $a['elements'][$k] ?? 0.0;
        }
        $result = $this->ml->stability($payload);
        return Response::json(['asteroid_id' => $a['id'], 'name' => $a['name'], 'stability' => $result]);
    }

    /**
     * @return array<string, mixed>
     */
    public function find(int $id): array
    {
        $stmt = $this->pdo->prepare('SELECT * FROM asteroids WHERE id = ?');
        $stmt->execute([$id]);
        $row = $stmt->fetch();
        if (!is_array($row)) {
            throw new HttpException(404, 'Asteroid not found');
        }
        return self::shape($row);
    }

    /**
     * @param array<mixed> $r
     * @return array<string, mixed>
     */
    public static function shape(array $r): array
    {
        $num = static fn (mixed $v): ?float => $v === null ? null : (float) $v;
        $p = $num($r['p_pha']);
        $fragile = (int) $r['fragile'] === 1;
        return [
            'id' => (int) $r['id'],
            'spk_ref' => (string) $r['spk_ref'],
            'name' => (string) $r['name'],
            'neo' => (int) $r['neo'] === 1,
            'pha' => (int) $r['pha'] === 1,
            'orbit_class' => $r['orbit_class'],
            'p_pha' => $p,
            'label_status' => $fragile ? 'FRAGILE' : (($p ?? 0.0) >= 0.95 ? 'STABLE-PHA' : 'STABLE-NON-PHA'),
            'elements' => [
                'e' => $num($r['e']), 'a' => $num($r['a']), 'q' => $num($r['q']), 'i' => $num($r['i']),
                'om' => $num($r['om']), 'w' => $num($r['w']), 'tp' => $num($r['tp']),
                'H' => $num($r['H']), 'diameter' => $num($r['diameter']), 'albedo' => $num($r['albedo']),
                'moid' => $num($r['moid']),
                'sigma_e' => $num($r['sigma_e']), 'sigma_q' => $num($r['sigma_q']), 'sigma_i' => $num($r['sigma_i']),
                'sigma_om' => $num($r['sigma_om']), 'sigma_w' => $num($r['sigma_w']),
            ],
        ];
    }
}
