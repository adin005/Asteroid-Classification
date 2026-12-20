<?php

declare(strict_types=1);

namespace App;

use App\Controller\AsteroidController;
use App\Controller\PredictionController;
use App\Http\HttpException;
use App\Http\Request;
use App\Http\Response;
use App\Service\AuthService;
use App\Service\MlClientInterface;
use PDO;

/**
 * Composition root: wires routes, CORS, auth and error handling.
 */
final class App
{
    private Router $router;
    private AuthService $auth;

    public function __construct(
        private readonly PDO $pdo,
        private readonly MlClientInterface $ml,
        private readonly Config $config,
    ) {
        $this->auth = new AuthService($pdo, $config->tokenTtlSeconds);
        $this->router = new Router();
        $this->routes();
    }

    private function routes(): void
    {
        $r = $this->router;
        $asteroids = new AsteroidController($this->pdo, $this->ml);
        $predictions = new PredictionController($this->pdo, $this->ml);

        $r->add('GET', '/api/health', fn (Request $q) => $this->health());
        $r->add('GET', '/api/model-info', fn (Request $q) => Response::json($this->ml->modelInfo()));

        $r->add('POST', '/api/auth/register', function (Request $q): Response {
            $b = $q->json();
            $res = $this->auth->register(self::str($b, 'name'), self::str($b, 'email'), self::str($b, 'password'));
            return Response::json($res, 201);
        });
        $r->add('POST', '/api/auth/login', function (Request $q): Response {
            $b = $q->json();
            return Response::json($this->auth->login(self::str($b, 'email'), self::str($b, 'password')));
        });
        $r->add('GET', '/api/auth/me', fn (Request $q) => Response::json(['user' => $this->requireUser($q)]));
        $r->add('POST', '/api/auth/logout', function (Request $q): Response {
            $this->requireUser($q);
            $this->auth->logout((string) $q->bearerToken());
            return Response::noContent();
        });

        $r->add('GET', '/api/asteroids', [$asteroids, 'index']);
        $r->add('GET', '/api/asteroids/{id}', [$asteroids, 'show']);
        $r->add('POST', '/api/asteroids/{id}/stability', [$asteroids, 'stability']);

        $r->add('POST', '/api/predictions', fn (Request $q, array $p) => $predictions->create($q, $p, $this->requireUser($q)));
        $r->add('GET', '/api/predictions', fn (Request $q, array $p) => $predictions->index($q, $p, $this->requireUser($q)));
        $r->add('GET', '/api/predictions/{id}', fn (Request $q, array $p) => $predictions->show($q, $p, $this->requireUser($q)));
    }

    public function handle(Request $request): Response
    {
        if ($request->method === 'OPTIONS') {
            return $this->cors($request, Response::noContent());
        }
        try {
            $response = $this->router->dispatch($request);
        } catch (HttpException $e) {
            $response = Response::error($e->status, $e->getMessage(), $e->details);
        } catch (\Throwable $e) {
            error_log('[backend-php] ' . $e::class . ': ' . $e->getMessage());
            $response = Response::error(500, 'Internal server error');
        }
        return $this->cors($request, $response);
    }

    private function cors(Request $request, Response $response): Response
    {
        $origin = $request->header('origin');
        $response = $response->withHeader('Vary', 'Origin');
        if ($origin !== null && (in_array($origin, $this->config->corsOrigins, true) || in_array('*', $this->config->corsOrigins, true))) {
            $response = $response
                ->withHeader('Access-Control-Allow-Origin', $origin)
                ->withHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
                ->withHeader('Access-Control-Allow-Headers', 'Content-Type, Authorization')
                ->withHeader('Access-Control-Max-Age', '600');
        }
        return $response;
    }

    private function health(): Response
    {
        $db = 'ok';
        try {
            $this->pdo->query('SELECT 1');
            $stmt = $this->pdo->query('SELECT COUNT(*) FROM asteroids');
            $catalog = $stmt === false ? 0 : (int) $stmt->fetchColumn();
        } catch (\Throwable) {
            $db = 'error';
            $catalog = 0;
        }
        try {
            $ml = $this->ml->health();
            $mlStatus = ($ml['status'] ?? null) === 'ok' ? 'ok' : 'degraded';
        } catch (\Throwable) {
            $mlStatus = 'unreachable';
        }
        $ok = $db === 'ok' && $mlStatus === 'ok';
        return Response::json([
            'status' => $ok ? 'ok' : 'degraded',
            'service' => 'backend-php',
            'version' => $this->config->appVersion,
            'php' => PHP_VERSION,
            'database' => $db,
            'catalog_size' => $catalog,
            'ml_service' => $mlStatus,
        ], $ok ? 200 : 503);
    }

    /**
     * @return array<string, mixed>
     */
    private function requireUser(Request $request): array
    {
        $user = $this->auth->userForToken($request->bearerToken());
        if ($user === null) {
            throw new HttpException(401, 'Authentication required');
        }
        return $user;
    }

    /**
     * @param array<string, mixed> $body
     */
    private static function str(array $body, string $key): string
    {
        $v = $body[$key] ?? '';
        return is_string($v) ? $v : '';
    }
}
