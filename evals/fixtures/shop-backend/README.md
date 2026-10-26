# shop-backend

쇼핑몰 주문·결제 API 서버입니다.

## 로컬에서 실행해 봅시다

이 프로젝트는 Java 21과 Docker를 필요로 합니다.

1. PostgreSQL 컨테이너를 띄운다.

   ```bash
   docker compose up -d db
   ```

2. 서버를 실행해요. 스키마가 없으면 서버가 시작되지 않아요.

   ```bash
   ./gradlew bootRun --args='--spring.profiles.active=local'
   ```

3. DB 마이그레이션을 적용함.

   ```bash
   ./gradlew flywayMigrate
   ```

단, seed 데이터는 `local` 프로필일 때만 들어간다. `dev` 프로필로 실행하면 빈 DB로 시작하니 주의 바람.

## 테스트는 이렇게 돌린다

테스트 시에는 Testcontainers에 의해 PostgreSQL이 자동으로 실행되어집니다. 그러므로 Docker가 실행 중인 상태를 가지고 있어야 한다.

```bash
./gradlew test
```

통합 테스트만 돌리려면 `--tests '*IntegrationTest'`를 붙이면 됨.
