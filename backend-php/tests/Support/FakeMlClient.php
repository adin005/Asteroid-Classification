<?php

declare(strict_types=1);

namespace Tests\Support;

use App\Http\HttpException;
use App\Service\MlClientInterface;

/** In-memory stand-in for the Python ml-service used by PHPUnit tests. */
final class FakeMlClient implements MlClientInterface
{
    /** @var list<array<string, mixed>> */
    public array $predictCalls = [];
    public bool $down = false;

    public function health(): array
    {
        if ($this->down) {
            throw new HttpException(502, 'ML service unavailable');
        }
        return ['status' => 'ok', 'service' => 'ml-service'];
    }

    public function modelInfo(): array
    {
        return ['version' => 'fake', 'models' => []];
    }

    public function predict(array $payload): array
    {
        $this->predictCalls[] = $payload;
        $hazard = ($payload['moid'] ?? 1.0) <= 0.05 && ($payload['H'] ?? 99.0) <= 22.0;
        return [
            'mode' => $payload['mode'] ?? 'full',
            'model_version' => 'fake-1',
            'hazardous_score' => $hazard ? 0.97 : 0.01,
            'decision' => $hazard ? 'HAZARDOUS' : 'SAFE',
            'prediction_set' => [$hazard ? 'hazardous' : 'safe'],
            'guarantee' => 'fake',
        ];
    }

    public function stability(array $payload): array
    {
        return ['p_pha' => 0.42, 'label_status' => 'FRAGILE', 'received' => $payload];
    }
}
