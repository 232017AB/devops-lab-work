<?php

declare(strict_types=1);

namespace App;

/** HTTP client for the Flask ML service (the model itself is Python-only). */
final class MlClient
{
    public function __construct(private readonly string $baseUrl, private readonly int $timeout = 15)
    {
    }

    public static function fromEnv(): self
    {
        return new self(rtrim(getenv('ML_SERVICE_URL') ?: 'http://backend:5000', '/'));
    }

    public function baseUrl(): string
    {
        return $this->baseUrl;
    }

    /**
     * @return array{status: int, body: mixed}
     */
    public function request(string $method, string $path, ?array $payload = null): array
    {
        $ch = curl_init($this->baseUrl . $path);
        $headers = ['Accept: application/json'];
        curl_setopt_array($ch, [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_CUSTOMREQUEST => $method,
            CURLOPT_CONNECTTIMEOUT => 5,
            CURLOPT_TIMEOUT => $this->timeout,
        ]);
        if ($payload !== null) {
            $headers[] = 'Content-Type: application/json';
            curl_setopt($ch, CURLOPT_POSTFIELDS, json_encode($payload));
        }
        curl_setopt($ch, CURLOPT_HTTPHEADER, $headers);

        $raw = curl_exec($ch);
        $status = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
        $error = curl_error($ch);

        if ($raw === false) {
            return ['status' => 0, 'body' => ['error' => 'ML service unreachable', 'detail' => $error]];
        }

        return ['status' => $status, 'body' => json_decode($raw, true)];
    }

    public function get(string $path): array
    {
        return $this->request('GET', $path);
    }

    public function post(string $path, array $payload): array
    {
        return $this->request('POST', $path, $payload);
    }
}
