#!/usr/bin/env bash
# Patches a COPY of Howl's evm-contracts (at b17ae056) so that each hash exit gas case, right before its measured
# hashExit call, writes the whole forge state (vm.dumpState) and the call itself (sender, target, calldata, block
# number and time) to files named by the EVC_HASH_EXIT_DUMP environment variable. Without that variable the suite
# runs exactly as before. Touches test/invariant/HashExit.t.sol (_measure only) and foundry.toml (fs_permissions).
# Linked libraries: set EVC_HASH_EXIT_EXTRA to their addresses (comma separated); their code goes to <base>.extra.json.
# Usage: patch-hash-exit-dump.sh <evm-contracts copy>
set -euo pipefail
D="$(realpath "${1:?usage}")"
T="$D/test/invariant/HashExit.t.sol"
grep -q 'EVC_HASH_EXIT_DUMP' "$T" && { echo "already patched"; exit 0; }
python3 - "$T" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
old = """        g = gasleft();
        _hashExit(e, payout);
        g -= gasleft();
    }"""
new = """        _evcDump(e, payout);
        g = gasleft();
        _hashExit(e, payout);
        g -= gasleft();
    }

    function _evcDump(Exit memory e, address payout) internal {
        EvcVm v = EvcVm(address(uint160(uint256(keccak256("hevm cheat code")))));
        string memory base = v.envOr("EVC_HASH_EXIT_DUMP", string(""));
        if (bytes(base).length == 0) return;
        bytes memory cd = abi.encodeCall(pool.hashExit, (e.o, e.siblings, e.k, e.n, e.a, payout));
        v.dumpState(string.concat(base, ".state.json"));
        // vm.dumpState leaves out the libraries forge links before the test; their code is written by address.
        address[] memory extra = v.envOr("EVC_HASH_EXIT_EXTRA", ",", new address[](0));
        string memory codes = "{";
        for (uint256 i; i < extra.length; ++i) {
            codes = string.concat(codes, i == 0 ? '"' : ',"', v.toString(extra[i]), '":"', v.toString(extra[i].code), '"');
        }
        v.writeFile(string.concat(base, ".extra.json"), string.concat(codes, "}"));
        v.writeFile(string.concat(base, ".call.json"), string.concat(
            '{"from":"', v.toString(address(this)), '","to":"', v.toString(address(pool)),
            '","input":"', v.toString(cd), '","number":', v.toString(block.number),
            ',"timestamp":', v.toString(block.timestamp), ',"chainId":', v.toString(block.chainid), "}"));
    }"""
assert s.count(old) == 1, "anchor not found once"
s = s.replace(old, new)
iface = """
interface EvcVm {
    function envOr(string calldata name, string calldata defaultValue) external view returns (string memory);
    function dumpState(string calldata path) external;
    function envOr(string calldata name, string calldata delim, address[] calldata defaultValue)
        external view returns (address[] memory);
    function writeFile(string calldata path, string calldata data) external;
    function toString(address value) external pure returns (string memory);
    function toString(bytes calldata value) external pure returns (string memory);
    function toString(uint256 value) external pure returns (string memory);
}

contract HashExitTest {"""
assert s.count("\ncontract HashExitTest {") == 1
s = s.replace("\ncontract HashExitTest {", iface, 1)
open(p, "w").write(s)
PY
# setUp starts the clock at 1,000,000; the endpoint picks its fork rules by block time, so the dump runs start it at
# 2027-02-01T00:00Z (also a whole number of days, like the cases' own day arithmetic expects).
grep -q 'vm.warp(1_000_000);' "$T" && sed -i 's/vm.warp(1_000_000);/vm.warp(1_801_440_000);/' "$T"
grep -q '^fs_permissions' "$D/foundry.toml" ||
  sed -i 's|^\[profile.default\]$|[profile.default]\nfs_permissions = [{ access = "read-write", path = "./evc-dump" }]|' "$D/foundry.toml"
mkdir -p "$D/evc-dump"
echo "patched $T and foundry.toml"
