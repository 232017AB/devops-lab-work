<?php

/**
 * PHP REST API gateway for the Student Early-Warning system.
 *
 * The ML model (XGBoost + DNN with a conformal layer) lives in the Python/Flask service.
 * This PHP service sits in front of it and adds:
 *   - input validation (same schema as Flask)
 *   - prediction history stored in SQLite
 *   - aggregate statistics for advisors
 *
 * Endpoints
 *   GET    /                    welcome message
 *   GET    /api/hello           connectivity check
 *   GET    /health              PHP, database and ML-service status
 *   GET    /stages              early-warning stages (proxied from Flask)
 *   POST   /predict             validate -> Flask /predict -> store -> return (+ id)
 *   GET    /predictions         history (?limit=1..200, ?risk_level=high|possible|low)
 *   GET    /predictions/{id}    one stored prediction
 *   DELETE /predictions/{id}    delete a stored prediction
 *   GET    /stats               totals, referral rate, counts by risk/stage/grade
 */

declare(strict_types=1);

require __DIR__ . '/../src/Response.php';
require __DIR__ . '/../src/Validator.php';
require __DIR__ . '/../src/MlClient.php';
require __DIR__ . '/../src/Database.php';

use App\Database;
use App\MlClient;
use App\Response;
use App\Validator;

Response::cors();

$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
$path = '/' . trim(parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/', '/');

if ($method === 'OPTIONS') {
    http_response_code(204);
    exit;
}

try {
    route($method, $path);
} catch (Throwable $e) {
    error_log('Unhandled error: ' . $e->getMessage());
    Response::error('Internal server error', 500);
}

function route(string $method, string $path): void
{
    if ($method === 'GET' && $path === '/') {
        Response::json(['message' => 'Welcome to the Student Early-Warning PHP Backend!']);
        return;
    }

    if ($method === 'GET' && $path === '/api/hello') {
        Response::json(['message' => 'Hello from PHP Backend!', 'status' => 'success']);
        return;
    }

    if ($method === 'GET' && $path === '/health') {
        $ml = MlClient::fromEnv();
        $mlHealth = $ml->get('/health');
        $dbOk = false;
        try {
            $dbOk = Database::fromEnv()->ping();
        } catch (Throwable $e) {
            error_log('DB health check failed: ' . $e->getMessage());
        }
        $mlOk = $mlHealth['status'] === 200;
        Response::json([
            'status' => $dbOk && $mlOk ? 'ok' : 'degraded',
            'php_version' => PHP_VERSION,
            'database' => $dbOk ? 'ok' : 'error',
            'ml_service' => [
                'url' => $ml->baseUrl(),
                'status' => $mlOk ? 'ok' : 'unreachable',
                'details' => $mlOk ? $mlHealth['body'] : null,
            ],
        ], $dbOk ? 200 : 503);
        return;
    }

    if ($method === 'GET' && $path === '/stages') {
        $res = MlClient::fromEnv()->get('/stages');
        Response::json($res['body'], $res['status'] ?: 502);
        return;
    }

    if ($method === 'POST' && $path === '/predict') {
        $input = json_decode(file_get_contents('php://input') ?: '', true);
        $check = Validator::validate($input);
        if (!$check['ok']) {
            Response::error($check['error'], 400, $check['details'] ?? []);
            return;
        }

        $res = MlClient::fromEnv()->post('/predict', $check['data']);
        if ($res['status'] !== 200 || !is_array($res['body'])) {
            $status = $res['status'] === 0 ? 502 : $res['status'];
            Response::json(is_array($res['body']) ? $res['body'] : ['error' => 'Bad response from ML service'], $status);
            return;
        }

        $id = Database::fromEnv()->insert($check['data'], $res['body']);
        Response::json(['id' => $id, 'served_by' => 'php-gateway'] + $res['body'], 201);
        return;
    }

    if ($method === 'GET' && $path === '/predictions') {
        $limit = max(1, min(200, (int) ($_GET['limit'] ?? 50)));
        $risk = $_GET['risk_level'] ?? null;
        if ($risk !== null && !in_array($risk, ['high', 'possible', 'low'], true)) {
            Response::error('risk_level must be one of high, possible, low');
            return;
        }
        $items = Database::fromEnv()->list($limit, $risk);
        Response::json(['count' => count($items), 'predictions' => $items]);
        return;
    }

    if (preg_match('#^/predictions/(\d+)$#', $path, $m)) {
        $db = Database::fromEnv();
        $id = (int) $m[1];
        if ($method === 'GET') {
            $row = $db->find($id);
            $row ? Response::json($row) : Response::error('Prediction not found', 404);
            return;
        }
        if ($method === 'DELETE') {
            $db->delete($id) ? Response::json(['deleted' => $id]) : Response::error('Prediction not found', 404);
            return;
        }
        Response::error('Method not allowed', 405);
        return;
    }

    if ($method === 'GET' && $path === '/stats') {
        Response::json(Database::fromEnv()->stats());
        return;
    }

    Response::error('Not found', 404, ['path' => $path, 'method' => $method]);
}
