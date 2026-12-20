<?php

declare(strict_types=1);

namespace Tests\Unit;

use App\Http\HttpException;
use App\Http\Request;
use App\Http\Response;
use App\Router;
use PHPUnit\Framework\TestCase;

final class RouterTest extends TestCase
{
    public function testMatchesPlaceholders(): void
    {
        $r = new Router();
        $r->add('GET', '/api/things/{id}', fn (Request $q, array $p) => Response::json(['id' => $p['id']]));
        $res = $r->dispatch(new Request('GET', '/api/things/42'));
        self::assertSame(['id' => '42'], $res->body);
    }

    public function testUnknownRouteIs404(): void
    {
        $this->expectException(HttpException::class);
        $this->expectExceptionCode(404);
        (new Router())->dispatch(new Request('GET', '/nope'));
    }

    public function testWrongMethodIs405(): void
    {
        $r = new Router();
        $r->add('POST', '/api/x', fn () => Response::noContent());
        try {
            $r->dispatch(new Request('GET', '/api/x'));
            self::fail('expected 405');
        } catch (HttpException $e) {
            self::assertSame(405, $e->status);
        }
    }

    public function testPlaceholderOnlyMatchesDigits(): void
    {
        $r = new Router();
        $r->add('GET', '/api/things/{id}', fn () => Response::noContent());
        $this->expectExceptionCode(404);
        $r->dispatch(new Request('GET', '/api/things/abc'));
    }
}
