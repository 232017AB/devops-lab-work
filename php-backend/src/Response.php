<?php

declare(strict_types=1);

namespace App;

/** Small helper for JSON responses and CORS headers. */
final class Response
{
    public static function json(mixed $data, int $status = 200): void
    {
        http_response_code($status);
        header('Content-Type: application/json; charset=utf-8');
        echo json_encode($data, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
    }

    public static function error(string $message, int $status = 400, array $extra = []): void
    {
        self::json(['error' => $message] + $extra, $status);
    }

    /** Allow the Angular dev server (or any origin listed in CORS_ORIGINS) to call the API. */
    public static function cors(): void
    {
        $allowed = array_filter(array_map(
            'trim',
            explode(',', getenv('CORS_ORIGINS') ?: 'http://localhost:4200,http://127.0.0.1:4200')
        ));
        $origin = $_SERVER['HTTP_ORIGIN'] ?? '';
        if ($origin !== '' && in_array($origin, $allowed, true)) {
            header('Access-Control-Allow-Origin: ' . $origin);
            header('Vary: Origin');
            header('Access-Control-Allow-Methods: GET, POST, DELETE, OPTIONS');
            header('Access-Control-Allow-Headers: Content-Type');
        }
    }
}
