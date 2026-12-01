FROM rust:1.85.1-bookworm AS build
WORKDIR /src
COPY Cargo.toml Cargo.lock ./
COPY src ./src
COPY web ./web
RUN cargo build --locked --release
FROM debian:bookworm-slim
COPY --from=build /src/target/release/strata-a08-spike /usr/local/bin/strata-node
USER 65534:65534
ENTRYPOINT ["/usr/local/bin/strata-node"]
