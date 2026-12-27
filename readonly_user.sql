-- Read-only user for the API. Run once as postgres, then set its password:
--   docker exec -it sera-db psql -U postgres -d sera -c '\password sera_okuyucu'
CREATE ROLE sera_okuyucu LOGIN;

GRANT SELECT ON greenhouses, sensor_readings TO sera_okuyucu;

-- seed.sql drops and recreates the tables; this keeps the read access afterwards.
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO sera_okuyucu;
