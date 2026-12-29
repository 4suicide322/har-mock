# har-mock

Turn a browser `.har` file into a local mock HTTP server.

## Install

    pip install .

## Usage

    har-mock file.har --port 8080
    har-mock file.har --stats

## Get a .har

DevTools → Network → Preserve log → Save all as HAR with content.

## Try it without your own HAR

    har-mock examples/sample.har --port 8080
    curl http://127.0.0.1:8080/api/hello


![demo](docs/demo1.png)

## License

MIT