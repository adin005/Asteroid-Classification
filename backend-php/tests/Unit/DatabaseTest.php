<?php

declare(strict_types=1);

namespace Tests\Unit;

use App\Database;
use PHPUnit\Framework\TestCase;

final class DatabaseTest extends TestCase
{
    public function testSeedIsIdempotent(): void
    {
        $pdo = Database::connect('sqlite::memory:');
        Database::migrate($pdo);
        Database::migrate($pdo);
        $csv = dirname(__DIR__) . '/fixtures/catalog.csv';
        self::assertSame(3, Database::seedCatalog($pdo, $csv));
        self::assertSame(0, Database::seedCatalog($pdo, $csv));
        $fragile = $pdo->query('SELECT COUNT(*) FROM asteroids WHERE fragile = 1');
        self::assertNotFalse($fragile);
        self::assertSame(1, (int) $fragile->fetchColumn());
    }

    public function testMissingCsvIsIgnored(): void
    {
        $pdo = Database::connect('sqlite::memory:');
        Database::migrate($pdo);
        self::assertSame(0, Database::seedCatalog($pdo, '/does/not/exist.csv'));
    }
}
