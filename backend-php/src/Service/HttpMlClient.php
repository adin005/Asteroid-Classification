<?php

declare(strict_types=1);

namespace App\Service;

use App\Http\HttpException;

/**
 * Talks to the Python ml-service over the internal Docker bridge network.
 */
final class HttpMlClient implements MlClientInterface
{
    public function __construct(private readonly string $baseUrl, private readonly int $timeoutSeconds = 20)
    {
    }

    public function health(): array
    {
        return $this->call('GET', '/health');
    }

    public function modelInfo(): array
    {
        return $this->call('GET', '/model-info');
    }

    public function predict(array $payload): array
    {
        return $this->call('POST', '/predict', $payload);
    }

    public function stability(array $payload): array
    {
        return $this->call('POST', '/stability', $payload);
    }

    /**
     * @param array<string, mixed>|null $payload
     * @return array<string, mixed>
     */
    private function call(string $method, string $path, ?array $payload = null): array
    {
        if ($method === '') {
            throw new \InvalidArgumentException('HTTP method required');
        }
        $ch = curl_init($this->baseUrl . $path);
        if ($ch === false) {
            throw new HttpException(502, 'ML service unavailable');
        }
        $opts = [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_CUSTOMREQUEST => $method,
            CURLOPT_TIMEOUT => $this->timeoutSeconds,
            CURLOPT_CONNECTTIMEOUT => 3,
            CURLOPT_HTTPHEADER => ['Accept: application/json', 'Content-Type: application/json'],
        ];
        if ($payload !== null) {
            $opts[CURLOPT_POSTFIELDS] = (string) json_encode($payload, JSON_PRESERVE_ZERO_FRACTION);
        }
        curl_setopt_array($ch, $opts);
        $raw = curl_exec($ch);
        $status = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
        if (!is_string($raw)) {
            throw new HttpException(502, 'ML service unavailable', ['reason' => curl_error($ch)]);
        }
        $data = json_decode($raw, true);
        if (!is_array($data)) {
            throw new HttpException(502, 'ML service returned an invalid response');
        }
        /** @var array<string, mixed> $data */
        if ($status >= 400) {
            $msg = is_string($data['error'] ?? null) ? $data['error'] : 'ML service error';
            // 4xx from the model service = bad input from our client: pass it through
            throw new HttpException($status < 500 ? 422 : 502, $msg, $data['missing'] ?? null);
        }
        return $data;
    }
}
