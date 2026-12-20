<?php

declare(strict_types=1);

namespace App\Service;

interface MlClientInterface
{
    /**
     * @return array<string, mixed>
     */
    public function health(): array;

    /**
     * @return array<string, mixed>
     */
    public function modelInfo(): array;

    /**
     * @param array<string, mixed> $payload
     * @return array<string, mixed>
     */
    public function predict(array $payload): array;

    /**
     * @param array<string, mixed> $payload
     * @return array<string, mixed>
     */
    public function stability(array $payload): array;
}
