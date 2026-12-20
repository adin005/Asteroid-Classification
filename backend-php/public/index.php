<?php

declare(strict_types=1);

use App\App;
use App\Config;
use App\Database;
use App\Http\Request;
use App\Service\HttpMlClient;

require dirname(__DIR__) . '/vendor/autoload.php';

$config = Config::fromEnv();
$pdo = Database::connect($config->dbDsn);
Database::migrate($pdo);
if ($config->catalogCsv !== null) {
    Database::seedCatalog($pdo, $config->catalogCsv);
}

$app = new App($pdo, new HttpMlClient($config->mlServiceUrl), $config);
$app->handle(Request::fromGlobals())->send();
