#!/bin/bash

set -o errexit -o nounset -o pipefail

mkdir -p tmp
mkdir -p vendor/generated

check_proto() {
    echo "cf1ec0ad32d6772a2bf852e17195e1616062c2afa2320a2eb3f8af7f7956d7e3  tmp/perfetto_trace.proto" | shasum -a 256 --check $@
}

# Generate python bindings from perfetto_trace.proto
if ! check_proto --status 2>/dev/null || [ ! -f vendor/generated/perfetto_trace_pb2.py ]; then
    echo "Downloading and generating python bindings from perfetto_trace.proto"
    # Download the proto file
    wget --no-verbose https://raw.githubusercontent.com/google/perfetto/993ddf5c3382546f1bf7437bb71a087e530e2900/protos/perfetto/trace/perfetto_trace.proto -O tmp/perfetto_trace.proto

    check_proto --quiet

    # Generate python code from proto. Pin the image: `latest` emits gencode for
    # protobuf 6.x, which refuses to load under the 5.28.2 runtime in pdm.lock.
    docker run --rm -v $(pwd):/ws -w /ws rvolosatovs/protoc@sha256:beb0f6c79da5808e500f12dff09ab1efef26c39bfde5dcb139a05d9179b1fc5d --proto_path=/ws/tmp --python_out=/ws/vendor/generated 'perfetto_trace.proto'
fi

