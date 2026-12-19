<?php

/**
 * Dependency-free unit tests for the PHP input validator.
 * Run: php tests/ValidatorTest.php   (exit code 0 = all passed)
 */

declare(strict_types=1);

require __DIR__ . '/../src/Validator.php';

use App\Validator;

$base = [
    'Medu' => 4, 'Fedu' => 4, 'reason' => 'course', 'studytime' => 2,
    'failures' => 0, 'Dalc' => 1, 'Walc' => 1, 'absences' => 6,
];

$cases = [
    'stage 0 without grades' => [$base, true, 0],
    'stage 1 with G1' => [$base + ['G1' => 10], true, 1],
    'stage 2 with G1 and G2' => [$base + ['G1' => 5, 'G2' => 6], true, 2],
    'null grades treated as missing' => [$base + ['G1' => null, 'G2' => null], true, 0],
    'G2 without G1 rejected' => [$base + ['G2' => 6], false, null],
    'missing field rejected' => [array_diff_key($base, ['Medu' => 1]), false, null],
    'extra field rejected' => [$base + ['foo' => 1], false, null],
    'out of range rejected' => [['absences' => 99] + $base, false, null],
    'bad reason rejected' => [['reason' => 'fun'] + $base, false, null],
    'string number rejected' => [['Medu' => '4'] + $base, false, null],
    'boolean rejected' => [['failures' => true] + $base, false, null],
    'list rejected' => [[1, 2, 3], false, null],
    'non-array rejected' => ['hello', false, null],
];

$failed = 0;
foreach ($cases as $name => [$input, $expectOk, $expectStage]) {
    $result = Validator::validate($input);
    $pass = $result['ok'] === $expectOk && (!$expectOk || $result['stage'] === $expectStage);
    echo ($pass ? 'PASS' : 'FAIL') . "  $name\n";
    if (!$pass) {
        $failed++;
        echo '      got: ' . json_encode($result) . "\n";
    }
}

echo "\n" . (count($cases) - $failed) . '/' . count($cases) . " passed\n";
exit($failed === 0 ? 0 : 1);
