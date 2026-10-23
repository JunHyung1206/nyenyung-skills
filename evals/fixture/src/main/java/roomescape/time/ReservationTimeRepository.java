package roomescape.time;

import java.util.List;
import java.util.Optional;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Repository;

@Repository
public class ReservationTimeRepository {

    private static final RowMapper<ReservationTime> ROW_MAPPER = (rs, rowNum) -> new ReservationTime(
            rs.getLong("id"),
            rs.getTime("start_at").toLocalTime()
    );

    private final JdbcTemplate jdbcTemplate;

    public ReservationTimeRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public Optional<ReservationTime> findById(Long id) {
        List<ReservationTime> times = jdbcTemplate.query(
                "SELECT id, start_at FROM reservation_time WHERE id = ?", ROW_MAPPER, id);
        return times.stream().findFirst();
    }
}
