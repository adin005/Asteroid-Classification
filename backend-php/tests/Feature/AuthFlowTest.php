<?php

declare(strict_types=1);

namespace Tests\Feature;

use Tests\Support\TestCase;

final class AuthFlowTest extends TestCase
{
    public function testRegisterLoginMeLogout(): void
    {
        $this->registerAndToken();
        [$s, $login] = $this->call('POST', '/api/auth/login', ['email' => 'NIDA@example.com', 'password' => 'correct-horse-1']);
        self::assertSame(200, $s);
        self::assertIsString($login['token']);
        $auth = ['Authorization' => 'Bearer ' . $login['token']];

        [$s, $me] = $this->call('GET', '/api/auth/me', null, $auth);
        self::assertSame(200, $s);
        self::assertIsArray($me['user']);
        self::assertSame('nida@example.com', $me['user']['email']);
        self::assertArrayNotHasKey('password_hash', $me['user']);

        [$s] = $this->call('POST', '/api/auth/logout', null, $auth);
        self::assertSame(204, $s);
        [$s] = $this->call('GET', '/api/auth/me', null, $auth);
        self::assertSame(401, $s);
    }

    public function testDuplicateEmailIsConflict(): void
    {
        $this->registerAndToken();
        [$s] = $this->call('POST', '/api/auth/register', ['name' => 'X', 'email' => 'nida@example.com', 'password' => '12345678']);
        self::assertSame(409, $s);
    }

    public function testWrongPasswordIs401(): void
    {
        $this->registerAndToken();
        [$s] = $this->call('POST', '/api/auth/login', ['email' => 'nida@example.com', 'password' => 'wrong-password']);
        self::assertSame(401, $s);
    }

    public function testRegisterValidation(): void
    {
        [$s, $b] = $this->call('POST', '/api/auth/register', ['name' => '', 'email' => 'bad', 'password' => 'short']);
        self::assertSame(422, $s);
        self::assertIsArray($b['details']);
        self::assertArrayHasKey('email', $b['details']);
        self::assertArrayHasKey('password', $b['details']);
    }

    public function testMalformedJsonIs400(): void
    {
        $req = new \App\Http\Request('POST', '/api/auth/login', [], [], '{not json');
        self::assertSame(400, $this->app->handle($req)->status);
    }
}
