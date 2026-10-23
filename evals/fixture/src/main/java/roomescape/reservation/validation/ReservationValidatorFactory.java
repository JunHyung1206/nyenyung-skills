package roomescape.reservation.validation;

import java.time.Clock;
import org.springframework.stereotype.Component;

@Component
public class ReservationValidatorFactory {

    private final Clock clock;

    public ReservationValidatorFactory(Clock clock) {
        this.clock = clock;
    }

    public ReservationValidator create() {
        return new DefaultReservationValidator(clock);
    }
}
