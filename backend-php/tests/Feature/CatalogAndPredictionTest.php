<?php

declare(strict_types=1);

namespace Tests\Feature;

use Tests\Support\TestCase;

final class CatalogAndPredictionTest extends TestCase
{
    public function testHealthReportsDependencies(): void
    {
        [$s, $b] = $this->call('GET', '/api/health');
        self::assertSame(200, $s);
        self::assertSame('ok', $b['ml_service']);
        self::assertSame(3, $b['catalog_size']);

        $this->ml->down = true;
        [$s, $b] = $this->call('GET', '/api/health');
        self::assertSame(503, $s);
        self::assertSame('unreachable', $b['ml_service']);
    }

    public function testCatalogListingFiltersAndDetail(): void
    {
        [$s, $b] = $this->call('GET', '/api/asteroids?limit=10');
        self::assertSame(200, $s);
        self::assertSame(3, $b['total']);
        self::assertIsArray($b['data']);
        self::assertSame('FRAGILE', $b['data'][0]['label_status'], 'fragile labels are listed first');

        [, $b] = $this->call('GET', '/api/asteroids?status=pha');
        self::assertSame(1, $b['total']);
        [, $b] = $this->call('GET', '/api/asteroids?search=ceres');
        self::assertSame(1, $b['total']);
        [$s] = $this->call('GET', '/api/asteroids?status=bogus');
        self::assertSame(422, $s);

        [$s, $b] = $this->call('GET', '/api/asteroids/2');
        self::assertSame(200, $s);
        self::assertIsArray($b['data']);
        self::assertStringContainsString('Geographos', $b['data']['name']);
        [$s] = $this->call('GET', '/api/asteroids/999');
        self::assertSame(404, $s);
    }

    public function testStabilityIsForwardedToMlService(): void
    {
        [$s, $b] = $this->call('POST', '/api/asteroids/3/stability', ['sigma_H' => 0.5]);
        self::assertSame(200, $s);
        self::assertIsArray($b['stability']);
        self::assertSame('FRAGILE', $b['stability']['label_status']);
        self::assertSame(0.5, $b['stability']['received']['sigma_H']);
        self::assertSame(0.0481, $b['stability']['received']['moid']);
    }

    public function testPredictionRequiresAuth(): void
    {
        [$s] = $this->call('POST', '/api/predictions', self::hazardousFeatures());
        self::assertSame(401, $s);
    }

    public function testPredictionIsValidatedStoredAndListed(): void
    {
        $auth = ['Authorization' => 'Bearer ' . $this->registerAndToken()];
        [$s, $b] = $this->call('POST', '/api/predictions', array_merge(self::hazardousFeatures(), ['asteroid_id' => 2]), $auth);
        self::assertSame(201, $s, (string) json_encode($b));
        self::assertIsArray($b['data']);
        self::assertSame('HAZARDOUS', $b['data']['decision']);
        self::assertSame(2, $b['data']['asteroid_id']);
        self::assertCount(1, $this->ml->predictCalls);
        self::assertArrayNotHasKey('asteroid_id', $this->ml->predictCalls[0]);

        [$s] = $this->call('POST', '/api/predictions', array_merge(self::hazardousFeatures(), ['moid' => 'x']), $auth);
        self::assertSame(422, $s);
        self::assertCount(1, $this->ml->predictCalls, 'invalid input never reaches the model');

        [$s, $list] = $this->call('GET', '/api/predictions', null, $auth);
        self::assertSame(200, $s);
        self::assertIsArray($list['data']);
        self::assertCount(1, $list['data']);
        $id = $list['data'][0]['id'];

        [$s] = $this->call('GET', '/api/predictions/' . $id, null, $auth);
        self::assertSame(200, $s);

        // another user cannot read it
        $other = ['Authorization' => 'Bearer ' . $this->registerAndToken('other@example.com')];
        [$s] = $this->call('GET', '/api/predictions/' . $id, null, $other);
        self::assertSame(404, $s);
    }

    public function testCorsPreflightAndHeaders(): void
    {
        [$s, , $h] = $this->call('OPTIONS', '/api/predictions', null, ['Origin' => 'http://localhost:4200']);
        self::assertSame(204, $s);
        self::assertSame('http://localhost:4200', $h['Access-Control-Allow-Origin']);
        self::assertStringContainsString('Authorization', $h['Access-Control-Allow-Headers']);

        [, , $h] = $this->call('GET', '/api/health', null, ['Origin' => 'http://evil.example']);
        self::assertArrayNotHasKey('Access-Control-Allow-Origin', $h);
    }

    public function testUnknownRouteAndMethod(): void
    {
        [$s] = $this->call('GET', '/api/unknown');
        self::assertSame(404, $s);
        [$s] = $this->call('DELETE', '/api/asteroids');
        self::assertSame(405, $s);
    }
}
