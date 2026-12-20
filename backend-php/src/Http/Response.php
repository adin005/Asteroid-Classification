<?php

declare(strict_types=1);

namespace App\Http;

final class Response
{
    /**
     * @param array<string, mixed>|list<mixed>|null $body
     * @param array<string, string> $headers
     */
    public function __construct(
        public readonly int $status = 200,
        public readonly ?array $body = null,
        public array $headers = [],
    ) {
    }

    /**
     * @param array<string, mixed>|list<mixed> $body
     */
    public static function json(array $body, int $status = 200): self
    {
        return new self($status, $body, ['Content-Type' => 'application/json']);
    }

    public static function error(int $status, string $message, mixed $details = null): self
    {
        $body = ['error' => $message];
        if ($details !== null) {
            $body['details'] = $details;
        }
        return self::json($body, $status);
    }

    public static function noContent(): self
    {
        return new self(204);
    }

    public function withHeader(string $name, string $value): self
    {
        $clone = clone $this;
        $clone->headers[$name] = $value;
        return $clone;
    }

    public function encodedBody(): string
    {
        if ($this->body === null) {
            return '';
        }
        return (string) json_encode($this->body, JSON_UNESCAPED_SLASHES | JSON_PRESERVE_ZERO_FRACTION);
    }

    public function send(): void
    {
        http_response_code($this->status);
        foreach ($this->headers as $name => $value) {
            header($name . ': ' . $value);
        }
        echo $this->encodedBody();
    }
}
