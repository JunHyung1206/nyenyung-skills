package roomescape.payment;

import java.time.LocalDateTime;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class PaymentRepository {

    private final JdbcTemplate jdbcTemplate;

    public PaymentRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public void save(Long reservationId, long amount, LocalDateTime paidAt) {
        jdbcTemplate.update(
                "INSERT INTO payment (reservation_id, amount, paid_at) VALUES (?, ?, ?)",
                reservationId, amount, paidAt);
    }
}
