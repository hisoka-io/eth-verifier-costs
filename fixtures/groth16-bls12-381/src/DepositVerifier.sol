// SPDX-License-Identifier: Apache-2.0
pragma solidity ^0.8.25;

/// Groth16 verifier on BLS12-381 through the EIP-2537 precompiles (0x0b G1ADD, 0x0c G1MSM, 0x0f PAIRING_CHECK).
/// Generated for one circuit; the verifying key is inlined. Fails closed: wrong lengths, an input at or above the
/// scalar order, a malformed or off-subgroup point (the precompiles reject it), or a precompile that is absent
/// (empty return data) all return false. Each precompile gets exactly its EIP-2537 price, so a malformed proof burns
/// a bounded amount of gas instead of everything forwarded.
contract DepositVerifier {
    uint256 internal constant R = 0x73eda753299d7d483339d80809a1d80553bda402fffe5bfeffffffff00000001;
    uint256 internal constant N_PUBLIC = 12;
    uint256 internal constant PROOF_BYTES = 512;

    function verify(bytes calldata proof, bytes32[] calldata publicInputs) external view returns (bool ok) {
        if (proof.length != PROOF_BYTES || publicInputs.length != N_PUBLIC) return false;
        for (uint256 i = 0; i < N_PUBLIC; ++i) {
            if (uint256(publicInputs[i]) >= R) return false;
        }
        assembly ("memory-safe") {
            let msm := mload(0x40)
            mstore(add(add(msm, 0x0), 0x0), 0x000000000000000000000000000000000347b62cef56fe0a16d7f9834a29102b)
            mstore(add(add(msm, 0x0), 0x20), 0xf6b7f2f2a8f0da27428df8830b574ce7f54a97258087221c8ef3eff30018fb86)
            mstore(add(add(msm, 0x0), 0x40), 0x0000000000000000000000000000000019820aec243b870610cee2f1592a4812)
            mstore(add(add(msm, 0x0), 0x60), 0x145aadcdee0405abeac4a153db66049fd2397668aa8eaecb39f27d65c8817cba)
            mstore(add(add(msm, 0xa0), 0x0), 0x000000000000000000000000000000000979fbe59d43da645fc7ba064a998155)
            mstore(add(add(msm, 0xa0), 0x20), 0x374a5cfe59aebfdc837e27cab26044d3bae66dabe26212c7810010cd1d3be923)
            mstore(add(add(msm, 0xa0), 0x40), 0x0000000000000000000000000000000010117e0fec51cd767d673ff0d2721eda)
            mstore(add(add(msm, 0xa0), 0x60), 0x6a34154ba73609d659ac1fc7b3fc006bedd2f216cb999d56f290238d0db1d8e6)
            mstore(add(add(msm, 0x140), 0x0), 0x00000000000000000000000000000000062fcd753be1756117cdbf472a74e6a1)
            mstore(add(add(msm, 0x140), 0x20), 0x927c399c54eeb4bef1217e13ad905711c2203d5ab4753b14df9c639535933aa8)
            mstore(add(add(msm, 0x140), 0x40), 0x0000000000000000000000000000000005c0daabc3a3ab34c364678fc3e8982d)
            mstore(add(add(msm, 0x140), 0x60), 0x7b6d9e8418eb723e9af6b268a3cafc1213579590a2ec291ece8f6dbcef968159)
            mstore(add(add(msm, 0x1e0), 0x0), 0x0000000000000000000000000000000007585a4b85d20dc10bf0d80cb5f239f8)
            mstore(add(add(msm, 0x1e0), 0x20), 0xf7429696997a04b070010c0526382eb17f9238e18c0c92d70d3d8921d4bb0ee7)
            mstore(add(add(msm, 0x1e0), 0x40), 0x0000000000000000000000000000000013a90e2cacae81a77a6e9f7702b5dc01)
            mstore(add(add(msm, 0x1e0), 0x60), 0xcf523fc20dfd2c63ff791270bf9fc394d01462137ec0be4be9a3824f3bd06c75)
            mstore(add(add(msm, 0x280), 0x0), 0x000000000000000000000000000000000bfbcc3e7035a39beac22811e1ef8131)
            mstore(add(add(msm, 0x280), 0x20), 0x8552064c819d06ef90e209fbc37284442e88efcdccdd49cf31a315b029bdd3d2)
            mstore(add(add(msm, 0x280), 0x40), 0x0000000000000000000000000000000004fd30eef7276a9634061c40ce1f750d)
            mstore(add(add(msm, 0x280), 0x60), 0x6d966c03a84536d1e5917fb0a7f7766abc5702550937b9b2acbe6ff0961587ef)
            mstore(add(add(msm, 0x320), 0x0), 0x0000000000000000000000000000000008e8e06169be16c0ac9a45dcc6c1c882)
            mstore(add(add(msm, 0x320), 0x20), 0x978d538c7d1548fe53078568e2b4528deb3e75956da5e20dcfd3f8aaaea2f06b)
            mstore(add(add(msm, 0x320), 0x40), 0x000000000000000000000000000000001868a0f9595c63537105c312ea978a2f)
            mstore(add(add(msm, 0x320), 0x60), 0x42ca94da4046c7ed1e7a84f8699b75710e49ecfb1418a2c5c468602433702557)
            mstore(add(add(msm, 0x3c0), 0x0), 0x0000000000000000000000000000000001d2ee66bcef0658ca6f022366ba7af6)
            mstore(add(add(msm, 0x3c0), 0x20), 0x8d994a02059994feb2391448bbcd84e13ff9f35f21796b1c00a3b8ea483eeaa6)
            mstore(add(add(msm, 0x3c0), 0x40), 0x0000000000000000000000000000000016fa6487c09731bd46592e5569d18a83)
            mstore(add(add(msm, 0x3c0), 0x60), 0xb9c9a2f582d97c3debb3b957bdcf4327ab9f4ff1a9424ddc216ffd80934a5492)
            mstore(add(add(msm, 0x460), 0x0), 0x00000000000000000000000000000000074652b1914487f3895072517c5e9399)
            mstore(add(add(msm, 0x460), 0x20), 0xfb117446f7a024ebaed9d2a112d21f5252335c96720e7a0a99fa8ab5e29e9739)
            mstore(add(add(msm, 0x460), 0x40), 0x000000000000000000000000000000000765b4322a448b6e8a2494ccbfb44108)
            mstore(add(add(msm, 0x460), 0x60), 0xe6e8324d951e47823920563221b23c149613505845f6b1e3bb725d3b527113b6)
            mstore(add(add(msm, 0x500), 0x0), 0x0000000000000000000000000000000011277c80d6915468d9a1c56029bf4821)
            mstore(add(add(msm, 0x500), 0x20), 0xba1a6aad379e67b17ef1cd1f8ec42fe9961207ef8cd4aed84c85df1464ce0023)
            mstore(add(add(msm, 0x500), 0x40), 0x0000000000000000000000000000000018ba890f26119cbf59eaa8b3611b4141)
            mstore(add(add(msm, 0x500), 0x60), 0x8c53c284abdd0810a32afde0f2f144eb858b7391c235b938f030752d287709fa)
            mstore(add(add(msm, 0x5a0), 0x0), 0x000000000000000000000000000000000deb3825feddbec11c3d9a1b1c9745b8)
            mstore(add(add(msm, 0x5a0), 0x20), 0x2d91d4296bd98577353b084c03d30523d9d7af4d0a6de1076a59fc362ee4ee9c)
            mstore(add(add(msm, 0x5a0), 0x40), 0x000000000000000000000000000000000840df365f71383b7b375748963dbe25)
            mstore(add(add(msm, 0x5a0), 0x60), 0xf801c9d63c20136b5c72788436f8a1879dc132ac4b5335a5a8ea8183a0601348)
            mstore(add(add(msm, 0x640), 0x0), 0x000000000000000000000000000000000a2ed24302b5e5f601c23189c6c62905)
            mstore(add(add(msm, 0x640), 0x20), 0xed0d70038a45c3bc5af3e0d74f92255f5e476daa88dd79c3ddc67eae98387352)
            mstore(add(add(msm, 0x640), 0x40), 0x0000000000000000000000000000000019b748096027502bea110ab6fa78a1f2)
            mstore(add(add(msm, 0x640), 0x60), 0x1e1d557efbc45c1565d7508823045f1d52faf78296751074145ff6160f584466)
            mstore(add(add(msm, 0x6e0), 0x0), 0x00000000000000000000000000000000048ced19aa81cb7dae94718576f12113)
            mstore(add(add(msm, 0x6e0), 0x20), 0x07caf951c52c04e17f32d0372a8a625178e265f3812fac545ea5a4084fc1de62)
            mstore(add(add(msm, 0x6e0), 0x40), 0x0000000000000000000000000000000010653d3cf4cb3057d5218083a779359e)
            mstore(add(add(msm, 0x6e0), 0x60), 0xe36efa6775dbb60d8b181476a38839b385089023197f0f6a2ade0b39e948ea13)
            for { let i := 0 } lt(i, N_PUBLIC) { i := add(i, 1) } {
                mstore(add(msm, add(mul(i, 160), 128)), calldataload(add(publicInputs.offset, mul(i, 32))))
            }
            let acc := add(msm, 1920)
            // L' = sum x_i * IC_(i+1)
            let s := staticcall(100512, 0x0c, msm, 1920, acc, 128)
            if or(iszero(s), iszero(eq(returndatasize(), 128))) { ok := 0 }
            if and(s, eq(returndatasize(), 128)) {
                // L = L' + IC0
                mstore(add(add(acc, 128), 0x0), 0x000000000000000000000000000000000b5db5c8cb37b292a44ef8335be4b390)
                mstore(add(add(acc, 128), 0x20), 0x4bfed97cb5a7c8ba31255324d57219f309d85271a73d270465ed6271e2febbe4)
                mstore(add(add(acc, 128), 0x40), 0x000000000000000000000000000000000f6c7c74ccc233e9851c5317685231c5)
                mstore(add(add(acc, 128), 0x60), 0xd6c022b4948632f85dba6764853cbb56635190db52c7c9a8fae5ce5514cecc3f)
                s := staticcall(375, 0x0b, acc, 256, acc, 128)
                if and(s, eq(returndatasize(), 128)) {
                    let p := add(acc, 256)
                    // pair 1: (A, B) from calldata
                    calldatacopy(p, proof.offset, 384)
                    // pair 2: (alpha, -beta)
                    mstore(add(add(p, 384), 0x0), 0x000000000000000000000000000000000421c2a4113546609c13f4e0c6644cf7)
                    mstore(add(add(p, 384), 0x20), 0xdeb7576e78af2063ce10155f25645d9308b3f61ca127208f7ee95ca1825e80d1)
                    mstore(add(add(p, 384), 0x40), 0x0000000000000000000000000000000010f096688a6423117b7232ec2c0afd39)
                    mstore(add(add(p, 384), 0x60), 0x2c8b6a4a7faaea2976205077b7267e499a2a091ca16b702590daba71f520e0dd)
                    mstore(add(add(p, 384), 0x80), 0x000000000000000000000000000000000040d16b254af5cbe0f43262031be672)
                    mstore(add(add(p, 384), 0xa0), 0xb3736a91c632dd8a7c844889d309944af8859fee27e51abd7b31e83b420ece69)
                    mstore(add(add(p, 384), 0xc0), 0x00000000000000000000000000000000111392bcf533a3c2ccc94b68202c1fbc)
                    mstore(add(add(p, 384), 0xe0), 0x4ad1751d14df09324dade244d1f24e5c2fd009665aacd7d8d89631f72da39bbb)
                    mstore(add(add(p, 384), 0x100), 0x0000000000000000000000000000000009f98611cfb2c43ea7b7f0d05bdfd459)
                    mstore(add(add(p, 384), 0x120), 0x97e05857fc65e410f8943062b91b874b9e782b129ec65883c7559510187649e7)
                    mstore(add(add(p, 384), 0x140), 0x000000000000000000000000000000000474403cd97c7c70c55dbfa6c7397241)
                    mstore(add(add(p, 384), 0x160), 0xa607e2eb57a943cf0bedd47b26de9b8af6623f30c882da64146c8549490220b6)
                    // pair 3: (L, -gamma)
                    mstore(add(p, 768), mload(acc))
                    mstore(add(p, 800), mload(add(acc, 32)))
                    mstore(add(p, 832), mload(add(acc, 64)))
                    mstore(add(p, 864), mload(add(acc, 96)))
                    mstore(add(add(p, 896), 0x0), 0x0000000000000000000000000000000012ca1468ad8400303480ee6d5484adfb)
                    mstore(add(add(p, 896), 0x20), 0x3c4d21543dbfdd1c743f9bd3660802e3db733e63e257d2101b9fb0d01dfdec6e)
                    mstore(add(add(p, 896), 0x40), 0x00000000000000000000000000000000047e3af9a12b899abced0f624fe2ba9e)
                    mstore(add(add(p, 896), 0x60), 0x9665a72457701765456de5834d8ed829f997ef3cb3fc1cf59caa0e37e9430abe)
                    mstore(add(add(p, 896), 0x80), 0x000000000000000000000000000000000a44ae2b69e22a329f0fab24779171e5)
                    mstore(add(add(p, 896), 0xa0), 0xd9547c32f6846f5c194bf8ba5a68c9ffbb5f340e5a17da85d18a659af3151ab4)
                    mstore(add(add(p, 896), 0xc0), 0x0000000000000000000000000000000014b7e3d99c32976981f5c5ee23c411f6)
                    mstore(add(add(p, 896), 0xe0), 0xf9428c60a25e39fe40722651ef43fb1f8ede055f2617be3c4233e5d662fc51b9)
                    // pair 4: (C, -delta)
                    calldatacopy(add(p, 1152), add(proof.offset, 384), 128)
                    mstore(add(add(p, 1280), 0x0), 0x0000000000000000000000000000000018670938cecf22a4a12de4fb371f7c0a)
                    mstore(add(add(p, 1280), 0x20), 0xb25022ca893b6095f67168ca72fec1c8a0eb0540b9d83e0381d712ca8ccf6a7d)
                    mstore(add(add(p, 1280), 0x40), 0x000000000000000000000000000000000c98adb104decd2e16929a0734530e06)
                    mstore(add(add(p, 1280), 0x60), 0x9a433d9f4e486625768a85e4d8bdafc50c61f8008cb7f49aa514023d004c2be3)
                    mstore(add(add(p, 1280), 0x80), 0x0000000000000000000000000000000007545f9f8e7d5a689275ed8be8a90864)
                    mstore(add(add(p, 1280), 0xa0), 0xf190635b3874215a07a2b9264447f0d3980d03e0c9697dd216723789a9e9c7d0)
                    mstore(add(add(p, 1280), 0xc0), 0x00000000000000000000000000000000009249cad4291ff16408f47ed4d00d6c)
                    mstore(add(add(p, 1280), 0xe0), 0x247aa67d5eae24d96f0cfa44f1e54d14011b0f6d661444afae1587764cbda8d5)
                    s := staticcall(168100, 0x0f, p, 1536, 0x00, 32)
                    ok := and(and(s, eq(returndatasize(), 32)), eq(mload(0x00), 1))
                }
            }
        }
    }
}

