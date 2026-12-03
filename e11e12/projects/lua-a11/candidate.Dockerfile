FROM python:3.13-slim@sha256:f82c96458eedc847b233e582eb31336f4954b39cae020b6dcf5b3ed0e5cbcd74
RUN sed -i 's|http://deb.debian.org/debian|https://mirrors.tuna.tsinghua.edu.cn/debian|g' /etc/apt/sources.list.d/debian.sources && apt-get -o Acquire::Retries=3 update && apt-get install -y --no-install-recommends build-essential git strace && rm -rf /var/lib/apt/lists/*
WORKDIR /work
COPY . .
RUN make a && cc stamp-probe.c liblua.a -lm -ldl -o stamp-probe
CMD ["./stamp-probe"]
