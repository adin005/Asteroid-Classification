<?php

declare(strict_types=1);

namespace App\Service;

use App\Http\HttpException;
use PDO;

/**
 * Users and opaque bearer-token sessions. Tokens are random 256-bit values;
 * only their SHA-256 hash is stored.
 */
final class AuthService
{
    public function __construct(private readonly PDO $pdo, private readonly int $ttlSeconds = 86400)
    {
    }

    /**
     * @return array{user: array<string, mixed>, token: string}
     */
    public function register(string $name, string $email, string $password): array
    {
        $name = trim($name);
        $email = strtolower(trim($email));
        $errors = [];
        if ($name === '' || mb_strlen($name) > 80) {
            $errors['name'] = 'Name is required (max 80 characters)';
        }
        if (filter_var($email, FILTER_VALIDATE_EMAIL) === false) {
            $errors['email'] = 'A valid email is required';
        }
        if (strlen($password) < 8) {
            $errors['password'] = 'Password must be at least 8 characters';
        }
        if ($errors !== []) {
            throw new HttpException(422, 'Validation failed', $errors);
        }
        $exists = $this->pdo->prepare('SELECT 1 FROM users WHERE email = ?');
        $exists->execute([$email]);
        if ($exists->fetchColumn() !== false) {
            throw new HttpException(409, 'Email already registered');
        }
        $stmt = $this->pdo->prepare('INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)');
        $stmt->execute([$name, $email, password_hash($password, PASSWORD_DEFAULT), gmdate('c')]);
        $id = (int) $this->pdo->lastInsertId();

        return ['user' => $this->findUser($id), 'token' => $this->issueToken($id)];
    }

    /**
     * @return array{user: array<string, mixed>, token: string}
     */
    public function login(string $email, string $password): array
    {
        $stmt = $this->pdo->prepare('SELECT id, password_hash FROM users WHERE email = ?');
        $stmt->execute([strtolower(trim($email))]);
        $row = $stmt->fetch();
        if (!is_array($row) || !password_verify($password, (string) $row['password_hash'])) {
            throw new HttpException(401, 'Invalid email or password');
        }
        $id = (int) $row['id'];
        return ['user' => $this->findUser($id), 'token' => $this->issueToken($id)];
    }

    /**
     * @return array<string, mixed>|null
     */
    public function userForToken(?string $token): ?array
    {
        if ($token === null) {
            return null;
        }
        $stmt = $this->pdo->prepare(
            'SELECT u.id, u.name, u.email, u.created_at FROM auth_tokens t JOIN users u ON u.id = t.user_id
             WHERE t.token_hash = ? AND t.expires_at > ?'
        );
        $stmt->execute([hash('sha256', $token), time()]);
        $row = $stmt->fetch();
        return is_array($row) ? $this->shape($row) : null;
    }

    public function logout(string $token): void
    {
        $this->pdo->prepare('DELETE FROM auth_tokens WHERE token_hash = ?')->execute([hash('sha256', $token)]);
    }

    private function issueToken(int $userId): string
    {
        $token = bin2hex(random_bytes(32));
        $this->pdo->prepare('DELETE FROM auth_tokens WHERE expires_at <= ?')->execute([time()]);
        $this->pdo->prepare('INSERT INTO auth_tokens (token_hash, user_id, expires_at) VALUES (?, ?, ?)')
            ->execute([hash('sha256', $token), $userId, time() + $this->ttlSeconds]);
        return $token;
    }

    /**
     * @return array<string, mixed>
     */
    private function findUser(int $id): array
    {
        $stmt = $this->pdo->prepare('SELECT id, name, email, created_at FROM users WHERE id = ?');
        $stmt->execute([$id]);
        $row = $stmt->fetch();
        if (!is_array($row)) {
            throw new HttpException(500, 'User vanished');
        }
        return $this->shape($row);
    }

    /**
     * @param array<mixed> $row
     * @return array<string, mixed>
     */
    private function shape(array $row): array
    {
        return [
            'id' => (int) $row['id'],
            'name' => (string) $row['name'],
            'email' => (string) $row['email'],
            'created_at' => (string) $row['created_at'],
        ];
    }
}
