-- =====================================================================
-- RentEase AI — PostgreSQL Schema (Module 2)
-- Operational (OLTP) store. Analytical history lives in HDFS/Hive.
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ---------------------------------------------------------------------
-- ENUM TYPES
-- ---------------------------------------------------------------------
CREATE TYPE user_role AS ENUM ('customer', 'admin', 'warehouse_manager', 'delivery_partner');
CREATE TYPE rental_status AS ENUM ('pending', 'confirmed', 'active', 'extended', 'returned', 'cancelled');
CREATE TYPE payment_status AS ENUM ('pending', 'success', 'failed', 'refunded');
CREATE TYPE payment_method AS ENUM ('card', 'upi', 'netbanking', 'wallet', 'mock');
CREATE TYPE notification_type AS ENUM ('info', 'success', 'warning', 'error');

-- ---------------------------------------------------------------------
-- USERS
-- ---------------------------------------------------------------------
CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    full_name       VARCHAR(150) NOT NULL,
    email           VARCHAR(150) UNIQUE NOT NULL,
    phone           VARCHAR(20),
    password_hash   VARCHAR(255) NOT NULL,
    role            user_role NOT NULL DEFAULT 'customer',
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    is_verified     BOOLEAN NOT NULL DEFAULT FALSE,
    address         TEXT,
    city            VARCHAR(100),
    created_at      TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_role ON users(role);

-- ---------------------------------------------------------------------
-- CATEGORIES
-- ---------------------------------------------------------------------
CREATE TABLE categories (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name            VARCHAR(100) UNIQUE NOT NULL,
    description     TEXT,
    created_at      TIMESTAMP NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------
-- APPLIANCES
-- ---------------------------------------------------------------------
CREATE TABLE appliances (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    category_id     UUID REFERENCES categories(id) ON DELETE SET NULL,
    name            VARCHAR(150) NOT NULL,
    brand           VARCHAR(100),
    description     TEXT,
    price_per_day   NUMERIC(10,2) NOT NULL CHECK (price_per_day >= 0),
    deposit_amount  NUMERIC(10,2) NOT NULL DEFAULT 0,
    image_url       TEXT,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    avg_rating      NUMERIC(3,2) DEFAULT 0,
    created_at      TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_appliances_category ON appliances(category_id);
CREATE INDEX idx_appliances_active ON appliances(is_active);

-- ---------------------------------------------------------------------
-- WAREHOUSES
-- ---------------------------------------------------------------------
CREATE TABLE warehouses (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name            VARCHAR(150) NOT NULL,
    city            VARCHAR(100) NOT NULL,
    address         TEXT,
    manager_id      UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at      TIMESTAMP NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------
-- INVENTORY  (appliance stock per warehouse)
-- ---------------------------------------------------------------------
CREATE TABLE inventory (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    appliance_id    UUID NOT NULL REFERENCES appliances(id) ON DELETE CASCADE,
    warehouse_id    UUID NOT NULL REFERENCES warehouses(id) ON DELETE CASCADE,
    quantity_total  INTEGER NOT NULL DEFAULT 0 CHECK (quantity_total >= 0),
    quantity_available INTEGER NOT NULL DEFAULT 0 CHECK (quantity_available >= 0),
    updated_at      TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE (appliance_id, warehouse_id)
);
CREATE INDEX idx_inventory_appliance ON inventory(appliance_id);
CREATE INDEX idx_inventory_warehouse ON inventory(warehouse_id);

-- ---------------------------------------------------------------------
-- RENTALS
-- ---------------------------------------------------------------------
CREATE TABLE rentals (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    appliance_id    UUID NOT NULL REFERENCES appliances(id) ON DELETE CASCADE,
    warehouse_id    UUID REFERENCES warehouses(id) ON DELETE SET NULL,
    status          rental_status NOT NULL DEFAULT 'pending',
    start_date      DATE NOT NULL,
    end_date        DATE NOT NULL,
    actual_return_date DATE,
    total_amount    NUMERIC(10,2) NOT NULL CHECK (total_amount >= 0),
    delivery_partner_id UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at      TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMP NOT NULL DEFAULT NOW(),
    CHECK (end_date >= start_date)
);
CREATE INDEX idx_rentals_user ON rentals(user_id);
CREATE INDEX idx_rentals_appliance ON rentals(appliance_id);
CREATE INDEX idx_rentals_status ON rentals(status);

-- ---------------------------------------------------------------------
-- PAYMENTS  (simulated/mock gateway)
-- ---------------------------------------------------------------------
CREATE TABLE payments (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    rental_id       UUID NOT NULL REFERENCES rentals(id) ON DELETE CASCADE,
    amount          NUMERIC(10,2) NOT NULL CHECK (amount >= 0),
    method          payment_method NOT NULL DEFAULT 'mock',
    status          payment_status NOT NULL DEFAULT 'pending',
    transaction_ref VARCHAR(100) UNIQUE,
    paid_at         TIMESTAMP,
    created_at      TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_payments_rental ON payments(rental_id);
CREATE INDEX idx_payments_status ON payments(status);

-- ---------------------------------------------------------------------
-- REVIEWS
-- ---------------------------------------------------------------------
CREATE TABLE reviews (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    rental_id       UUID NOT NULL REFERENCES rentals(id) ON DELETE CASCADE,
    appliance_id    UUID NOT NULL REFERENCES appliances(id) ON DELETE CASCADE,
    rating          INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment         TEXT,
    created_at      TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE (rental_id)
);
CREATE INDEX idx_reviews_appliance ON reviews(appliance_id);

-- ---------------------------------------------------------------------
-- WISHLISTS
-- ---------------------------------------------------------------------
CREATE TABLE wishlists (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    appliance_id    UUID NOT NULL REFERENCES appliances(id) ON DELETE CASCADE,
    created_at      TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, appliance_id)
);

-- ---------------------------------------------------------------------
-- NOTIFICATIONS
-- ---------------------------------------------------------------------
CREATE TABLE notifications (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title           VARCHAR(200) NOT NULL,
    message         TEXT NOT NULL,
    type            notification_type NOT NULL DEFAULT 'info',
    is_read         BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_notifications_user ON notifications(user_id, is_read);

-- ---------------------------------------------------------------------
-- RECOMMENDATIONS  (cached ML output, served to frontend fast)
-- ---------------------------------------------------------------------
CREATE TABLE recommendations (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    appliance_id    UUID NOT NULL REFERENCES appliances(id) ON DELETE CASCADE,
    score           NUMERIC(5,4) NOT NULL,
    model_version   VARCHAR(50),
    generated_at    TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_recommendations_user ON recommendations(user_id);

-- ---------------------------------------------------------------------
-- PREDICTIONS  (generic store for churn/fraud/demand/pricing/delivery outputs)
-- ---------------------------------------------------------------------
CREATE TABLE predictions (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    prediction_type VARCHAR(50) NOT NULL,        -- e.g. 'churn', 'fraud', 'demand', 'pricing', 'delivery_time'
    entity_id       UUID NOT NULL,               -- could be user_id, rental_id, appliance_id depending on type
    result          JSONB NOT NULL,              -- flexible output payload
    model_version   VARCHAR(50),
    created_at      TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_predictions_type_entity ON predictions(prediction_type, entity_id);

-- ---------------------------------------------------------------------
-- USER ACTIVITY LOGS  (short-term staging mirror; full history -> Kafka/HDFS/Hive)
-- ---------------------------------------------------------------------
CREATE TABLE user_activity_logs (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id         UUID REFERENCES users(id) ON DELETE SET NULL,
    event_type      VARCHAR(50) NOT NULL,        -- login, search, product_view, wishlist, booking, payment, cancellation, review, logout
    event_payload   JSONB,
    ip_address      VARCHAR(45),
    created_at      TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_activity_user ON user_activity_logs(user_id);
CREATE INDEX idx_activity_event_type ON user_activity_logs(event_type);
CREATE INDEX idx_activity_created ON user_activity_logs(created_at);

-- ---------------------------------------------------------------------
-- AUDIT LOGS  (admin/security trail)
-- ---------------------------------------------------------------------
CREATE TABLE audit_logs (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    actor_id        UUID REFERENCES users(id) ON DELETE SET NULL,
    action          VARCHAR(100) NOT NULL,       -- e.g. 'UPDATE_INVENTORY', 'DELETE_USER'
    target_table    VARCHAR(100),
    target_id       UUID,
    details         JSONB,
    created_at      TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_audit_actor ON audit_logs(actor_id);

-- ---------------------------------------------------------------------
-- TRIGGER: auto-update updated_at columns
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trigger_set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER set_updated_at_users BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION trigger_set_updated_at();
CREATE TRIGGER set_updated_at_appliances BEFORE UPDATE ON appliances
    FOR EACH ROW EXECUTE FUNCTION trigger_set_updated_at();
CREATE TRIGGER set_updated_at_rentals BEFORE UPDATE ON rentals
    FOR EACH ROW EXECUTE FUNCTION trigger_set_updated_at();
