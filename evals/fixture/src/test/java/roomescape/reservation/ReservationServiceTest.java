package roomescape.reservation;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.LocalDate;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class ReservationServiceTest {

    @Autowired
    private ReservationService reservationService;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @BeforeEach
    void setUp() {
        jdbcTemplate.update("DELETE FROM payment");
        jdbcTemplate.update("DELETE FROM reservation");
        jdbcTemplate.update("DELETE FROM reservation_time");
        jdbcTemplate.update("INSERT INTO reservation_time (id, start_at) VALUES (1, '10:00')");
    }

    @Test
    void 예약을_생성한다() {
        LocalDate date = LocalDate.now().plusDays(1);

        ReservationResponse response = reservationService.create(new ReservationRequest("브라운", date, 1L));

        assertThat(response.id()).isNotNull();
        assertThat(reservationService.findAll()).hasSize(1);
    }

    @Test
    void 같은_날짜와_시간에는_중복_예약할_수_없다() {
        LocalDate date = LocalDate.now().plusDays(1);
        reservationService.create(new ReservationRequest("브라운", date, 1L));

        assertThatThrownBy(() -> reservationService.create(new ReservationRequest("솔라", date, 1L)))
                .isInstanceOf(IllegalStateException.class);
    }
}
