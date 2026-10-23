package roomescape.reservation.validation;

import java.time.Clock;
import java.time.LocalDate;
import java.time.LocalDateTime;
import roomescape.time.ReservationTime;

public class DefaultReservationValidator implements ReservationValidator {

    private final Clock clock;

    public DefaultReservationValidator(Clock clock) {
        this.clock = clock;
    }

    @Override
    public void validate(LocalDate date, ReservationTime time) {
        LocalDateTime reservedAt = LocalDateTime.of(date, time.getStartAt());
        if (reservedAt.isBefore(LocalDateTime.now(clock))) {
            throw new IllegalArgumentException("지난 시간에는 예약할 수 없습니다.");
        }
    }
}
