# MTT Command Line Interfaces
load("@tradefed_cluster//tradefed_cluster:adapter.bzl", "Fileset", "FilesetEntry", "py_library", "py_test", "pytype_strict_binary", "third_party", "zip_dir")

package(default_applicable_licenses = ["//multitest_transport:license"])

licenses(["notice"])

exports_files(["seccomp.json"])

pytype_strict_binary(
    name = "cli",
    srcs = ["cli.py"],
    test_lib = True,
    visibility = ["//visibility:private"],
    deps = [":cli_lib"],
)

py_library(
    name = "cli_lib",
    srcs = [
        "cli.py",
    ],
    data = [
        "seccomp.json",
    ] + glob(["compose/**"]),
    strict_deps = False,
    deps = [
        ":cli_util_lib",
        ":command_util_lib",
        ":google_auth_util_lib",
        ":host_util_lib",
        ":node_lib",
        ":ssh_util_lib",
        "@com_google_deviceinfra//src/devtools/deviceinfra/host/daemon/proto:health_service_py_proto",
        "//multitest_transport/util:env_lib",
        "//multitest_transport/util:worker_lab_health_client",
        "@tradefed_cluster//tradefed_cluster/configs:lab_config_py_pb2",
        third_party("packaging"),
        third_party("six"),
    ],
)

py_library(
    name = "cli_util_lib",
    srcs = [
        "cli_util.py",
    ],
    strict_deps = False,
    deps = [
        ":command_util_lib",
        ":gcs_file_util_lib",
        ":google_auth_util_lib",
        ":version_data_lib",
        third_party("google/cloud/logging"),
        third_party("requests"),
        third_party("six"),
    ],
)

py_library(
    name = "cluster_lib",
    srcs = [
        "cluster.py",
    ],
    strict_deps = False,
    deps = [
        ":command_util_lib",
    ],
)

py_library(
    name = "command_util_lib",
    srcs = [
        "command_util.py",
    ],
    strict_deps = False,
    deps = [
        ":common",
        ":google_auth_util_lib",
        ":ssh_util_lib",
        third_party("six"),
    ],
)

py_library(
    name = "common",
    srcs = [
        "common.py",
    ],
    strict_deps = False,
)

py_library(
    name = "gcs_file_util_lib",
    srcs = [
        "gcs_file_util.py",
    ],
    strict_deps = False,
    deps = [
        third_party("google/cloud/storage"),
    ],
)

py_library(
    name = "google_auth_util_lib",
    srcs = [
        "google_auth_util.py",
    ],
    strict_deps = False,
    deps = [
        third_party("apiclient"),
        third_party("google/auth:transport/requests"),
        third_party("google/oauth2:credentials"),
        third_party("google/oauth2:service_account"),
        third_party("google/cloud/secretmanager"),
    ],
)

pytype_strict_binary(
    name = "lab_cli",
    srcs = ["lab_cli.py"],
    test_lib = True,
    deps = [
        ":lab_cli_lib",
        third_party("dateutil"),
    ],
)

py_library(
    name = "lab_cli_lib",
    srcs = [
        "lab_cli.py",
    ],
    strict_deps = False,
    deps = [
        ":cli_util_lib",
        ":command_util_lib",
        ":google_auth_util_lib",
        ":host_util_lib",
    ],
)

py_library(
    name = "host_util_lib",
    srcs = [
        "host_util.py",
    ],
    strict_deps = False,
    deps = [
        ":command_util_lib",
        ":control_server_util_lib",
        ":gcs_file_util_lib",
        ":google_auth_util_lib",
        ":ssh_util_lib",
        "@tradefed_cluster//tradefed_cluster/configs:lab_config_lib",
    ],
)

py_library(
    name = "control_server_util_lib",
    srcs = [
        "control_server_util.py",
    ],
    strict_deps = False,
    deps = [
        ":google_auth_util_lib",
        "@tradefed_cluster//tradefed_cluster/configs:lab_config_lib",
        third_party("apiclient"),
        third_party("google_auth_httplib2"),
    ],
)

py_library(
    name = "ssh_util_lib",
    srcs = [
        "ssh_util.py",
    ],
    strict_deps = False,
    deps = [
        ":common",
        third_party("attr"),
    ],
)

py_library(
    name = "unittest_util_lib",
    testonly = 1,
    srcs = [
        "unittest_util.py",
    ],
    strict_deps = False,
    deps = [
        third_party("six"),
    ],
)

py_library(
    name = "version_data_lib",
    srcs = [
        "version.py",
    ],
    strict_deps = False,
)

py_library(
    name = "compose_directory_lib",
    srcs = [
        "compose_directory.py",
    ],
    data = glob(["compose/**"]),
    strict_deps = False,
)

py_library(
    name = "gcp_api_util_lib",
    srcs = [
        "gcp_api_util.py",
    ],
    strict_deps = False,
)

py_library(
    name = "gcp_param_manager_lib",
    srcs = [
        "gcp_param_manager.py",
    ],
    strict_deps = False,
    deps = [
        ":gcp_api_util_lib",
        ":google_auth_util_lib",
        third_party("apiclient"),
        "//third_party/py/google/auth:credentials",
    ],
)

py_library(
    name = "gcp_endpoints_client_lib",
    srcs = [
        "gcp_endpoints_client.py",
    ],
    strict_deps = False,
    deps = [
        ":gcp_api_util_lib",
        ":google_auth_util_lib",
        third_party("apiclient"),
        "//third_party/py/google/auth:credentials",
    ],
)

py_library(
    name = "node_permissions_lib",
    srcs = [
        "node_permissions.py",
    ],
    strict_deps = False,
)

py_library(
    name = "node_config_lib",
    srcs = [
        "node_config.py",
    ],
    strict_deps = False,
    deps = [
        ":command_util_lib",
        ":gcp_param_manager_lib",
        ":google_auth_util_lib",
        ":host_env_lib",
        ":node_permissions_lib",
        "//third_party/py/google/protobuf",
        "@tradefed_cluster//tradefed_cluster/configs:lab_config_lib",
        "@tradefed_cluster//tradefed_cluster/configs:lab_config_py_pb2",
        third_party("jinja2"),
        third_party("strictyaml"),
        third_party("yaml"),
    ],
)

py_library(
    name = "release_directory_lib",
    srcs = [
        "release_directory.py",
    ],
    strict_deps = False,
    deps = [
        ":node_permissions_lib",
        third_party("yaml"),
    ],
)

py_library(
    name = "node_lock_lib",
    srcs = [
        "node_lock.py",
    ],
    strict_deps = False,
    deps = [
        ":node_permissions_lib",
    ],
)

py_library(
    name = "node_auto_rollout_lib",
    srcs = [
        "node_auto_rollout.py",
    ],
    strict_deps = False,
    deps = [
        ":google_auth_util_lib",
        ":node_permissions_lib",
        third_party("google/auth:transport/requests"),
    ],
)

py_library(
    name = "node_provision_lib",
    srcs = [
        "node_provision.py",
    ],
    strict_deps = False,
    deps = [
        ":docker_image_lib",
        ":node_auto_rollout_lib",
        ":node_lock_lib",
        ":node_permissions_lib",
        ":node_state_lib",
    ],
)

py_library(
    name = "node_state_lib",
    srcs = [
        "node_state.py",
    ],
    strict_deps = False,
    deps = [
        ":compose_directory_lib",
        ":docker_image_lib",
        ":host_env_lib",
        ":node_config_lib",
        ":node_lock_lib",
        ":node_permissions_lib",
        ":process_executor_lib",
        ":release_directory_lib",
        third_party("yaml"),
    ],
)

py_library(
    name = "host_env_lib",
    srcs = [
        "host_env.py",
    ],
    strict_deps = False,
)

py_library(
    name = "node_init_lib",
    srcs = [
        "node_init.py",
    ],
    strict_deps = False,
    deps = [
        ":host_env_lib",
        ":node_permissions_lib",
        third_party("yaml"),
    ],
)

py_library(
    name = "node_join_lib",
    srcs = [
        "node_join.py",
    ],
    strict_deps = False,
    deps = [
        ":gcp_endpoints_client_lib",
        ":gcp_param_manager_lib",
        ":node_config_lib",
        ":node_permissions_lib",
        third_party("yaml"),
    ],
)

py_library(
    name = "node_lib",
    srcs = [
        "node.py",
    ],
    strict_deps = False,
    deps = [
        ":host_env_lib",
        ":node_auto_rollout_lib",
        ":node_init_lib",
        ":node_join_lib",
        ":node_permissions_lib",
        ":node_provision_lib",
        ":node_state_lib",
    ],
)

py_library(
    name = "docker_image_lib",
    srcs = [
        "docker_image.py",
    ],
    strict_deps = False,
    deps = [
        ":command_util_lib",
    ],
)

py_library(
    name = "process_executor_lib",
    srcs = [
        "process_executor.py",
    ],
    strict_deps = False,
    deps = [
        ":command_util_lib",
        ":common",
        third_party("yaml"),
    ],
)

# Test

py_test(
    name = "cli_test",
    srcs = [
        "cli_test.py",
    ],
    strict_deps = False,
    deps = [
        ":cli_lib",
        ":cli_util_lib",
        ":command_util_lib",
        ":common",
        ":google_auth_util_lib",
        ":unittest_util_lib",
        "@com_google_deviceinfra//src/devtools/deviceinfra/host/daemon/proto:health_service_py_proto",
        "//third_party/py/google/protobuf:use_fast_cpp_protos",  # Automatically added go/proto_python_upb_flip
        "//multitest_transport/util:worker_lab_health_client",
        "@tradefed_cluster//tradefed_cluster/configs:lab_config_lib",
        third_party("absl/testing:absltest"),
        third_party("absl/testing:parameterized"),
    ],
)

py_test(
    name = "cli_util_test",
    srcs = [
        "cli_util_test.py",
    ],
    strict_deps = False,
    deps = [
        ":cli_util_lib",
        ":unittest_util_lib",
        "//third_party/py/google/protobuf:use_fast_cpp_protos",  # Automatically added go/proto_python_upb_flip
        third_party("absl/testing:absltest"),
        third_party("absl/testing:parameterized"),
    ],
)

py_test(
    name = "command_util_test",
    srcs = [
        "command_util_test.py",
    ],
    strict_deps = False,
    deps = [
        ":command_util_lib",
        ":ssh_util_lib",
        "//third_party/py/google/protobuf:use_fast_cpp_protos",  # Automatically added go/proto_python_upb_flip
        third_party("absl/testing:absltest"),
    ],
)

py_test(
    name = "gcs_file_util_test",
    srcs = [
        "gcs_file_util_test.py",
    ],
    strict_deps = False,
    deps = [
        ":gcs_file_util_lib",
        "//third_party/py/google/protobuf:use_fast_cpp_protos",  # Automatically added go/proto_python_upb_flip
        "@tradefed_cluster//tradefed_cluster/configs:lab_config_lib",
        third_party("absl/testing:absltest"),
    ],
)

py_test(
    name = "google_auth_util_test",
    srcs = [
        "google_auth_util_test.py",
    ],
    strict_deps = False,
    deps = [
        ":google_auth_util_lib",
        "//third_party/py/google/protobuf:use_fast_cpp_protos",  # Automatically added go/proto_python_upb_flip
        third_party("absl/testing:absltest"),
    ],
)

py_test(
    name = "host_util_test",
    srcs = [
        "host_util_test.py",
    ],
    strict_deps = False,
    deps = [
        ":host_util_lib",
        ":ssh_util_lib",
        "//third_party/py/google/protobuf:use_fast_cpp_protos",  # Automatically added go/proto_python_upb_flip
        third_party("absl/testing:absltest"),
        third_party("absl/testing:parameterized"),
    ],
)

py_test(
    name = "control_server_util_test",
    srcs = [
        "control_server_util_test.py",
    ],
    strict_deps = False,
    deps = [
        ":control_server_util_lib",
        "//third_party/py/google/protobuf:use_fast_cpp_protos",  # Automatically added go/proto_python_upb_flip
        third_party("apiclient"),
        third_party("absl/testing:absltest"),
    ],
)

py_test(
    name = "lab_cli_test",
    srcs = [
        "lab_cli_test.py",
    ],
    strict_deps = False,
    deps = [
        ":lab_cli_lib",
        ":unittest_util_lib",
        "//third_party/py/google/protobuf:use_fast_cpp_protos",  # Automatically added go/proto_python_upb_flip
        "@tradefed_cluster//tradefed_cluster/configs:lab_config_lib",
        third_party("absl/testing:absltest"),
        third_party("absl/testing:parameterized"),
    ],
)

py_test(
    name = "ssh_util_test",
    srcs = [
        "ssh_util_test.py",
    ],
    strict_deps = False,
    deps = [
        ":ssh_util_lib",
        "//third_party/py/google/protobuf:use_fast_cpp_protos",  # Automatically added go/proto_python_upb_flip
        third_party("absl/testing:absltest"),
        third_party("absl/testing:parameterized"),
    ],
)

py_test(
    name = "compose_directory_test",
    srcs = [
        "compose_directory_test.py",
    ],
    data = glob(["compose/**"]),
    strict_deps = False,
    deps = [
        ":compose_directory_lib",
        third_party("absl/testing:absltest"),
    ],
)

py_test(
    name = "node_permissions_test",
    srcs = [
        "node_permissions_test.py",
    ],
    strict_deps = False,
    deps = [
        ":node_permissions_lib",
        third_party("absl/testing:absltest"),
    ],
)

py_test(
    name = "node_config_test",
    srcs = [
        "node_config_test.py",
    ],
    strict_deps = False,
    deps = [
        ":gcp_param_manager_lib",
        ":node_config_lib",
        ":node_permissions_lib",
        "@tradefed_cluster//tradefed_cluster/configs:lab_config_lib",
        third_party("absl/testing:absltest"),
        third_party("yaml"),
    ],
)

py_test(
    name = "gcp_param_manager_test",
    srcs = [
        "gcp_param_manager_test.py",
    ],
    strict_deps = False,
    deps = [
        ":gcp_param_manager_lib",
        ":google_auth_util_lib",
        third_party("absl/testing:absltest"),
        third_party("apiclient"),
    ],
)

py_test(
    name = "gcp_endpoints_client_test",
    srcs = [
        "gcp_endpoints_client_test.py",
    ],
    strict_deps = False,
    deps = [
        ":gcp_endpoints_client_lib",
        ":google_auth_util_lib",
        third_party("absl/testing:absltest"),
        third_party("apiclient"),
    ],
)

py_test(
    name = "release_directory_test",
    srcs = [
        "release_directory_test.py",
    ],
    strict_deps = False,
    deps = [
        ":node_permissions_lib",
        ":release_directory_lib",
        third_party("absl/testing:absltest"),
        third_party("yaml"),
    ],
)

py_test(
    name = "node_state_test",
    srcs = [
        "node_state_test.py",
    ],
    strict_deps = False,
    deps = [
        ":common",
        ":compose_directory_lib",
        ":docker_image_lib",
        ":host_env_lib",
        ":node_config_lib",
        ":node_lock_lib",
        ":node_permissions_lib",
        ":node_state_lib",
        ":process_executor_lib",
        ":release_directory_lib",
        third_party("absl/testing:absltest"),
        third_party("yaml"),
    ],
)

py_test(
    name = "node_lock_test",
    srcs = [
        "node_lock_test.py",
    ],
    strict_deps = False,
    deps = [
        ":node_lock_lib",
        ":node_permissions_lib",
        third_party("absl/testing:absltest"),
    ],
)

py_test(
    name = "node_provision_test",
    srcs = [
        "node_provision_test.py",
    ],
    strict_deps = False,
    deps = [
        ":docker_image_lib",
        ":node_lock_lib",
        ":node_permissions_lib",
        ":node_provision_lib",
        third_party("absl/testing:absltest"),
    ],
)

py_test(
    name = "node_auto_rollout_test",
    srcs = [
        "node_auto_rollout_test.py",
    ],
    strict_deps = False,
    deps = [
        ":google_auth_util_lib",
        ":node_auto_rollout_lib",
        ":node_permissions_lib",
        third_party("absl/testing:absltest"),
        third_party("google/auth:transport/requests"),
    ],
)

py_test(
    name = "host_env_test",
    srcs = [
        "host_env_test.py",
    ],
    strict_deps = False,
    deps = [
        ":host_env_lib",
        third_party("absl/testing:absltest"),
    ],
)

py_test(
    name = "node_init_test",
    srcs = [
        "node_init_test.py",
    ],
    strict_deps = False,
    deps = [
        ":host_env_lib",
        ":node_init_lib",
        ":node_permissions_lib",
        third_party("absl/testing:absltest"),
        third_party("yaml"),
    ],
)

py_test(
    name = "node_test",
    srcs = [
        "node_test.py",
    ],
    strict_deps = False,
    deps = [
        ":host_env_lib",
        ":node_auto_rollout_lib",
        ":node_init_lib",
        ":node_join_lib",
        ":node_lib",
        ":node_permissions_lib",
        ":node_provision_lib",
        ":node_state_lib",
        third_party("absl/testing:absltest"),
    ],
)

py_test(
    name = "gcp_api_util_test",
    srcs = [
        "gcp_api_util_test.py",
    ],
    strict_deps = False,
    deps = [
        ":gcp_api_util_lib",
        third_party("absl/testing:absltest"),
    ],
)

py_test(
    name = "node_join_test",
    srcs = [
        "node_join_test.py",
    ],
    strict_deps = False,
    deps = [
        ":gcp_endpoints_client_lib",
        ":gcp_param_manager_lib",
        ":node_config_lib",
        ":node_join_lib",
        ":node_permissions_lib",
        third_party("absl/testing:absltest"),
        third_party("yaml"),
    ],
)

py_test(
    name = "docker_image_test",
    srcs = [
        "docker_image_test.py",
    ],
    strict_deps = False,
    deps = [
        ":command_util_lib",
        ":common",
        ":docker_image_lib",
        third_party("absl/testing:absltest"),
    ],
)

py_test(
    name = "process_executor_test",
    srcs = [
        "process_executor_test.py",
    ],
    strict_deps = False,
    deps = [
        ":command_util_lib",
        ":common",
        ":process_executor_lib",
        third_party("absl/testing:absltest"),
        third_party("yaml"),
    ],
)

# Run with blaze test cli:integration_test --test_arg=...
py_test(
    name = "integration_test",
    srcs = [
        "integration_test.py",
    ],
    data = [
        ":cli",
    ],
    features = ["-enable_relr"],
    strict_deps = False,
    tags = ["local"],
    deps = [
        "//third_party/py/absl/flags",
        "//third_party/py/google/protobuf:use_fast_cpp_protos",  # Automatically added go/proto_python_upb_flip
        third_party("absl/testing:absltest"),
        # TODO: remove six
        third_party("six"),
    ],
)

