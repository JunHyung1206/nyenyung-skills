package roomescape.reservation.validation;

import java.time.LocalDate;
import roomescape.time.ReservationTime;

public interface ReservationValidator {

    void validate(LocalDate date, ReservationTime time);
}
