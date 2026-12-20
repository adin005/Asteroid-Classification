<?php

declare(strict_types=1);

namespace App\Service;

use App\Http\HttpException;

/**
 * Validates the 9 orbital/physical features before they reach the model,
 * with physically meaningful ranges.
 */
final class FeatureValidator
{
    /** @var array<string, array{min: float|null, max: float|null, optional: bool}> */
    public const FEATURES = [
        'e' => ['min' => 0.0, 'max' => 0.9999, 'optional' => false],
        'a' => ['min' => 0.0, 'max' => null, 'optional' => false],
        'q' => ['min' => 0.0, 'max' => null, 'optional' => false],
        'i' => ['min' => 0.0, 'max' => 180.0, 'optional' => false],
        'tp' => ['min' => null, 'max' => null, 'optional' => false],
        'H' => ['min' => -5.0, 'max' => 40.0, 'optional' => false],
        'diameter' => ['min' => 0.0, 'max' => null, 'optional' => true],
        'albedo' => ['min' => 0.0, 'max' => 1.0, 'optional' => true],
        'moid' => ['min' => 0.0, 'max' => null, 'optional' => false],
    ];

    public const MODES = ['full', 'leakage_free'];

    /**
     * @param array<string, mixed> $input
     * @return array<string, float|string|null>
     */
    public static function validate(array $input): array
    {
        $mode = $input['mode'] ?? 'full';
        if (!is_string($mode) || !in_array($mode, self::MODES, true)) {
            throw new HttpException(422, 'Validation failed', ['mode' => 'mode must be full or leakage_free']);
        }
        $out = ['mode' => $mode];
        $errors = [];
        foreach (self::FEATURES as $name => $rule) {
            $v = $input[$name] ?? null;
            if ($v === null || $v === '') {
                if ($rule['optional']) {
                    $out[$name] = null;
                } else {
                    $errors[$name] = 'required';
                }
                continue;
            }
            if (!is_int($v) && !is_float($v) && !(is_string($v) && is_numeric($v))) {
                $errors[$name] = 'must be a number';
                continue;
            }
            $f = (float) $v;
            if (($rule['min'] !== null && $f < $rule['min']) || ($rule['max'] !== null && $f > $rule['max'])) {
                $errors[$name] = sprintf('out of range [%s, %s]', var_export($rule['min'], true), var_export($rule['max'], true));
                continue;
            }
            $out[$name] = $f;
        }
        $a = $out['a'] ?? null;
        $e = $out['e'] ?? null;
        $q = $out['q'] ?? null;
        if ($errors === [] && is_float($a) && is_float($e) && is_float($q)
            && abs($a * (1 - $e) - $q) > 0.05 * max($q, 0.01)) {
            $errors['q'] = 'inconsistent with a(1 - e)';
        }
        if ($errors !== []) {
            throw new HttpException(422, 'Validation failed', $errors);
        }
        return $out;
    }
}
