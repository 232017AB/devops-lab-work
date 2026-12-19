<?php

declare(strict_types=1);

namespace App;

/**
 * Validates /predict input with the same schema as the Flask backend, so bad requests
 * are rejected at the PHP layer before they reach the ML service.
 */
final class Validator
{
    public const REQUIRED = ['Medu', 'Fedu', 'reason', 'studytime', 'failures', 'Dalc', 'Walc', 'absences'];
    public const OPTIONAL = ['G1', 'G2'];
    public const REASONS = ['course', 'home', 'reputation', 'other'];
    public const RANGES = [
        'Medu' => [0, 4],
        'Fedu' => [0, 4],
        'studytime' => [1, 4],
        'failures' => [0, 3],
        'Dalc' => [1, 5],
        'Walc' => [1, 5],
        'absences' => [0, 75],
        'G1' => [0, 20],
        'G2' => [0, 20],
    ];

    /**
     * @return array{ok: bool, data?: array, stage?: int, error?: string, details?: array}
     */
    public static function validate(mixed $input): array
    {
        if (!is_array($input) || array_is_list($input) && $input !== []) {
            return ['ok' => false, 'error' => 'Expected a JSON object'];
        }

        $allowed = array_merge(self::REQUIRED, self::OPTIONAL);
        $missing = array_values(array_diff(self::REQUIRED, array_keys($input)));
        $extra = array_values(array_diff(array_keys($input), $allowed));
        if ($missing || $extra) {
            return [
                'ok' => false,
                'error' => 'Input schema mismatch',
                'details' => ['missing' => $missing, 'extra' => $extra],
            ];
        }

        $clean = [];
        foreach ($allowed as $field) {
            $value = $input[$field] ?? null;
            if (in_array($field, self::OPTIONAL, true) && $value === null) {
                continue;
            }
            if ($field === 'reason') {
                if (!is_string($value) || !in_array($value, self::REASONS, true)) {
                    return self::invalid('reason must be one of ' . implode(', ', self::REASONS));
                }
                $clean[$field] = $value;
                continue;
            }
            if (!is_int($value) && !is_float($value)) {
                return self::invalid("$field must be a number");
            }
            [$low, $high] = self::RANGES[$field];
            if ($value < $low || $value > $high) {
                return self::invalid("$field must be between $low and $high");
            }
            $clean[$field] = $value;
        }

        $hasG1 = array_key_exists('G1', $clean);
        $hasG2 = array_key_exists('G2', $clean);
        if ($hasG2 && !$hasG1) {
            return self::invalid('G2 requires G1');
        }

        return ['ok' => true, 'data' => $clean, 'stage' => $hasG2 ? 2 : ($hasG1 ? 1 : 0)];
    }

    private static function invalid(string $detail): array
    {
        return ['ok' => false, 'error' => 'Invalid input', 'details' => ['detail' => $detail]];
    }
}
