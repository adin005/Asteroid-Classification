<?php

declare(strict_types=1);

namespace App;

/**
 * Runtime configuration, read from environment variables (.env via Compose).
 */
final class Config
{
    /**
     * @param list<string> $corsOrigins
     */
    public function __construct(
        public readonly string $dbDsn,
        public readonly string $mlServiceUrl,
        public readonly array $corsOrigins,
        public readonly ?string $catalogCsv,
        public readonly int $tokenTtlSeconds = 86400,
        public readonly string $appVersion = 'dev',
    ) {
    }

    public static function fromEnv(): self
    {
        $env = static fn (string $k, string $d): string => is_string(getenv($k)) && getenv($k) !== '' ? (string) getenv($k) : $d;
        $origins = array_values(array_filter(array_map('trim', explode(',', $env('CORS_ALLOWED_ORIGINS', 'http://localhost:4200')))));
        $csv = $env('CATALOG_CSV', '');

        return new self(
            $env('DB_DSN', 'sqlite:' . dirname(__DIR__) . '/data/app.sqlite'),
            rtrim($env('ML_SERVICE_URL', 'http://ml-service:5000'), '/'),
            $origins,
            $csv === '' ? null : $csv,
            (int) $env('TOKEN_TTL_SECONDS', '86400'),
            $env('APP_VERSION', 'dev'),
        );
    }
}
