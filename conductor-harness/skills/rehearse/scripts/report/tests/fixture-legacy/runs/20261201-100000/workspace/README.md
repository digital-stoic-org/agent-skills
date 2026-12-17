# Hello World server

- Start: `nohup node server.js > server.log 2>&1 & echo $! > server.pid`
- Stop: `kill $(cat server.pid)`
