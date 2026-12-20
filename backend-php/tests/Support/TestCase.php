<?php

declare(strict_types=1);

namespace Tests\Support;

use App\App;
use App\Config;
use App\Database;
use App\Http\Request;
use PDO;

abstract class TestCase extends \PHPUnit\Framework\TestCase
{
    protected PDO $pdo;
    protected FakeMlClient $ml;
    protected App $app;

    protected function setUp(): void
    {
        $this->pdo = Database::connect('sqlite::memory:');
        Database::migrate($this->pdo);
        Database::seedCatalog($this->pdo, dirname(__DIR__) . '/fixtures/catalog.csv');
        $this->ml = new FakeMlClient();
        $config = new Config('sqlite::memory:', 'http://ml.invalid', ['http://localhost:4200'], null, 3600, 'test');
        $this->app = new App($this->pdo, $this->ml, $config);
    }

    /**
     * @param array<string, mixed>|null $json
     * @param array<string, string> $headers
     * @return array{0: int, 1: array<string, mixed>, 2: array<string, string>}
     */
    protected function call(string $method, string $uri, ?array $json = null, array $headers = []): array
    {
        $path = (string) parse_url($uri, PHP_URL_PATH);
        parse_str((string) parse_url($uri, PHP_URL_QUERY), $query);
        $q = [];
        foreach ($query as $k => $v) {
            if (is_string($v)) {
                $q[(string) $k] = $v;
            }
        }
        $lower = [];
        foreach ($headers as $k => $v) {
            $lower[strtolower($k)] = $v;
        }
        $req = new Request($method, $path, $q, $lower, $json === null ? '' : (string) json_encode($json));
        $res = $this->app->handle($req);
        $body = json_decode($res->encodedBody(), true);
        /** @var array<string, mixed> $decoded */
        $decoded = is_array($body) ? $body : [];
        return [$res->status, $decoded, $res->headers];
    }

    protected function registerAndToken(string $email = 'nida@example.com'): string
    {
        [$status, $body] = $this->call('POST', '/api/auth/register', [
            'name' => 'Nida', 'email' => $email, 'password' => 'correct-horse-1',
        ]);
        self::assertSame(201, $status);
        self::assertIsString($body['token']);
        return $body['token'];
    }

    /** @return array<string, float|string|null> */
    protected static function hazardousFeatures(): array
    {
        return ['e' => 0.8270213269059251, 'a' => 1.078168924000127, 'q' => 0.1865002298448085,
            'i' => 22.82211332714178, 'tp' => 2459191.2305841125, 'H' => 16.9, 'diameter' => 1.0,
            'albedo' => 0.51, 'moid' => 0.0342447];
    }
}
