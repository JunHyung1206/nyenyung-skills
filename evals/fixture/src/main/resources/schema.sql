CREATE TABLE reservation_time
(
    id       BIGINT AUTO_INCREMENT PRIMARY KEY,
    start_at TIME NOT NULL
);

CREATE TABLE reservation
(
    id      BIGINT AUTO_INCREMENT PRIMARY KEY,
    name    VARCHAR(50) NOT NULL,
    date    DATE        NOT NULL,
    time_id BIGINT      NOT NULL,
    FOREIGN KEY (time_id) REFERENCES reservation_time (id)
);

CREATE TABLE payment
(
    id             BIGINT AUTO_INCREMENT PRIMARY KEY,
    reservation_id BIGINT    NOT NULL,
    amount         BIGINT    NOT NULL,
    paid_at        TIMESTAMP NOT NULL,
    FOREIGN KEY (reservation_id) REFERENCES reservation (id)
);
