package roomescape.payment;

import java.time.Clock;
import java.time.LocalDateTime;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    private final PaymentRepository paymentRepository;
    private final Clock clock;

    public PaymentService(PaymentRepository paymentRepository, Clock clock) {
        this.paymentRepository = paymentRepository;
        this.clock = clock;
    }

    public void pay(Long reservationId, long amount) {
        paymentRepository.save(reservationId, amount, LocalDateTime.now(clock));
    }
}
