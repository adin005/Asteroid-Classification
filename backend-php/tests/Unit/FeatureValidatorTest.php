<?php

declare(strict_types=1);

namespace Tests\Unit;

use App\Http\HttpException;
use App\Service\FeatureValidator;
use PHPUnit\Framework\TestCase;
use Tests\Support\TestCase as AppTestCase;

final class FeatureValidatorTest extends TestCase
{
    /** @return array<string, float|string|null> */
    private function valid(): array
    {
        return (new \ReflectionMethod(AppTestCase::class, 'hazardousFeatures'))->invoke(null);
    }

    public function testAcceptsValidFeaturesAndDefaultsMode(): void
    {
        $out = FeatureValidator::validate($this->valid());
        self::assertSame('full', $out['mode']);
        self::assertSame(16.9, $out['H']);
    }

    public function testOptionalFieldsMayBeNull(): void
    {
        $out = FeatureValidator::validate(array_merge($this->valid(), ['diameter' => null, 'albedo' => '']));
        self::assertNull($out['diameter']);
        self::assertNull($out['albedo']);
    }

    public function testNumericStringsAreAccepted(): void
    {
        $out = FeatureValidator::validate(array_merge($this->valid(), ['H' => '18.5']));
        self::assertSame(18.5, $out['H']);
    }

    /**
     * @return iterable<string, array{array<string, mixed>, string}>
     */
    public static function invalidProvider(): iterable
    {
        yield 'missing moid' => [['moid' => null], 'moid'];
        yield 'not numeric' => [['H' => 'big'], 'H'];
        yield 'eccentricity open orbit' => [['e' => 1.5], 'e'];
        yield 'albedo above 1' => [['albedo' => 1.2], 'albedo'];
        yield 'inclination above 180' => [['i' => 200], 'i'];
        yield 'q inconsistent with a and e' => [['q' => 0.9], 'q'];
        yield 'bad mode' => [['mode' => 'magic'], 'mode'];
    }

    /**
     * @param array<string, mixed> $override
     */
    #[\PHPUnit\Framework\Attributes\DataProvider('invalidProvider')]
    public function testRejectsInvalid(array $override, string $field): void
    {
        try {
            FeatureValidator::validate(array_merge($this->valid(), $override));
            self::fail('expected validation error');
        } catch (HttpException $e) {
            self::assertSame(422, $e->status);
            self::assertIsArray($e->details);
            self::assertArrayHasKey($field, $e->details);
        }
    }
}
