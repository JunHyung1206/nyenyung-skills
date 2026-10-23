package roomescape.reservation;

import java.util.List;
import org.springframework.stereotype.Service;
import roomescape.reservation.validation.ReservationValidator;
import roomescape.reservation.validation.ReservationValidatorFactory;
import roomescape.time.ReservationTime;
import roomescape.time.ReservationTimeRepository;

@Service
public class ReservationService {

    private final ReservationRepository reservationRepository;
    private final ReservationTimeRepository reservationTimeRepository;
    private final ReservationValidatorFactory reservationValidatorFactory;

    public ReservationService(
            ReservationRepository reservationRepository,
            ReservationTimeRepository reservationTimeRepository,
            ReservationValidatorFactory reservationValidatorFactory
    ) {
        this.reservationRepository = reservationRepository;
        this.reservationTimeRepository = reservationTimeRepository;
        this.reservationValidatorFactory = reservationValidatorFactory;
    }

    public List<ReservationResponse> findAll() {
        return reservationRepository.findAll().stream()
                .map(ReservationResponse::from)
                .toList();
    }

    public ReservationResponse create(ReservationRequest request) {
        ReservationTime time = reservationTimeRepository.findById(request.timeId())
                .orElseThrow(() -> new IllegalArgumentException("존재하지 않는 예약 시간입니다."));
        ReservationValidator validator = reservationValidatorFactory.create();
        validator.validate(request.date(), time);

        if (reservationRepository.existsByDateAndTimeId(request.date(), request.timeId())) {
            throw new IllegalStateException("이미 예약된 날짜와 시간입니다.");
        }
        Reservation saved = reservationRepository.save(new Reservation(request.name(), request.date(), time));
        return ReservationResponse.from(saved);
    }

    public void delete(Long id) {
        reservationRepository.deleteById(id);
    }
}
