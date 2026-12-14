// SPDX-License-Identifier: Apache-2.0
pragma solidity ^0.8.25;

/// Groth16 verifier on BLS12-381 through the EIP-2537 precompiles (0x0b G1ADD, 0x0c G1MSM, 0x0f PAIRING_CHECK).
/// Generated for one circuit; the verifying key is inlined. Fails closed: wrong lengths, an input at or above the
/// scalar order, a malformed or off-subgroup point (the precompiles reject it), or a precompile that is absent
/// (empty return data) all return false. Each precompile gets exactly its EIP-2537 price, so a malformed proof burns
/// a bounded amount of gas instead of everything forwarded.
contract WithdrawVerifier {
    uint256 internal constant R = 0x73eda753299d7d483339d80809a1d80553bda402fffe5bfeffffffff00000001;
    uint256 internal constant N_PUBLIC = 18;
    uint256 internal constant PROOF_BYTES = 512;

    function verify(bytes calldata proof, bytes32[] calldata publicInputs) external view returns (bool ok) {
        if (proof.length != PROOF_BYTES || publicInputs.length != N_PUBLIC) return false;
        for (uint256 i = 0; i < N_PUBLIC; ++i) {
            if (uint256(publicInputs[i]) >= R) return false;
        }
        assembly ("memory-safe") {
            let msm := mload(0x40)
            mstore(add(add(msm, 0x0), 0x0), 0x0000000000000000000000000000000010547e1c9e20d8526ef791219b62c5b1)
            mstore(add(add(msm, 0x0), 0x20), 0x5b1b3e362895126817e76902bfe96589c5f9669546614ea3ea405b0c7392a54e)
            mstore(add(add(msm, 0x0), 0x40), 0x0000000000000000000000000000000018e29efa641bdb4d5b435d2c6787537b)
            mstore(add(add(msm, 0x0), 0x60), 0x5744babbd7e7fe5759252a0f2370a14d17edc85acbdff0df5e542a294606df3f)
            mstore(add(add(msm, 0xa0), 0x0), 0x000000000000000000000000000000000ef343efb7c1ed85eb364b33593ab3e3)
            mstore(add(add(msm, 0xa0), 0x20), 0x9bc2da8aa68cc501f93f23b08109befa8369307ba6862eba3ad3c726fd489668)
            mstore(add(add(msm, 0xa0), 0x40), 0x00000000000000000000000000000000025ba6496f9ad8e37dfe38a29e33695f)
            mstore(add(add(msm, 0xa0), 0x60), 0xed84a408971e2e7138a0a93b30ddfceae8cc1eb1a9b6cf23ad11a198693eb158)
            mstore(add(add(msm, 0x140), 0x0), 0x0000000000000000000000000000000018450a380f23b98fcc2f4a0a7ffb8991)
            mstore(add(add(msm, 0x140), 0x20), 0x4a4820060eb05436bda3e49f047ccfddddb6fec07a94e83d16e7066ab8f32bcb)
            mstore(add(add(msm, 0x140), 0x40), 0x00000000000000000000000000000000001cef42fbd2c076a1715afb04a1caae)
            mstore(add(add(msm, 0x140), 0x60), 0x6a8a442aa9ab70a44e8c54744e5299d8110de763cae2acf1708d01f9ff62ac7d)
            mstore(add(add(msm, 0x1e0), 0x0), 0x0000000000000000000000000000000007735643154b07c96c091ecd9262e03d)
            mstore(add(add(msm, 0x1e0), 0x20), 0x27a39d6585b4831407dac9506b44208ad3c60115c394040619adbad5e4618b98)
            mstore(add(add(msm, 0x1e0), 0x40), 0x000000000000000000000000000000000800948f0a6e91e703c7e5752e839380)
            mstore(add(add(msm, 0x1e0), 0x60), 0xe8af79ca0c5ee2e20752fc0bab56bc4d0a127f935b5b5ca433029d7900c03382)
            mstore(add(add(msm, 0x280), 0x0), 0x0000000000000000000000000000000015ccbe6cc58f409a48b44ce94e2c850f)
            mstore(add(add(msm, 0x280), 0x20), 0xa0afde5ebf060cc38c78c70d4fe7746507f33bb0b17cdf1fb822e39e77032af5)
            mstore(add(add(msm, 0x280), 0x40), 0x000000000000000000000000000000000c6f270575556f576fb8e0da90c05908)
            mstore(add(add(msm, 0x280), 0x60), 0xc64c69397e038641c90c6a6248545e1b81b4bac311b9d6c845ab8485724f81e8)
            mstore(add(add(msm, 0x320), 0x0), 0x000000000000000000000000000000001a00f04f4a6fd463c1ffef90607128d7)
            mstore(add(add(msm, 0x320), 0x20), 0x29734a0785815ca0af932e1d023237dd8ce773434b66fc5949c42de3e1cf5271)
            mstore(add(add(msm, 0x320), 0x40), 0x0000000000000000000000000000000000e8a8e7ec47b24825d45bf4418ccfd5)
            mstore(add(add(msm, 0x320), 0x60), 0x28319144f64d2497d697d630f9ae925064f9184d4e1c0553053821b085951637)
            mstore(add(add(msm, 0x3c0), 0x0), 0x0000000000000000000000000000000018e7d4cde2067cc15a3478ba6aa9d687)
            mstore(add(add(msm, 0x3c0), 0x20), 0x4cb14945dbde391bf87b0621c9c2497a161cb47fb707caf8ac7af7c7535502a7)
            mstore(add(add(msm, 0x3c0), 0x40), 0x00000000000000000000000000000000017e9c9f03c9b339c90331a706f3e624)
            mstore(add(add(msm, 0x3c0), 0x60), 0xa3311a1ad415517fabffbf81473ba6d469ca7a560fcd4d8380428a32068cb35a)
            mstore(add(add(msm, 0x460), 0x0), 0x0000000000000000000000000000000011f410f9d2ee7b84f24f4caa26482498)
            mstore(add(add(msm, 0x460), 0x20), 0xa13428ddc535656a2d488b314a1102e1c8584f93e7a6f124c1e7d94a30089270)
            mstore(add(add(msm, 0x460), 0x40), 0x000000000000000000000000000000000f16fdd27539aa87a8283f0b9efbfb11)
            mstore(add(add(msm, 0x460), 0x60), 0xd0568c75a11bb09dccfa0d12b29ecb9cf531e8d26e8f5c0546cec7a7aa995870)
            mstore(add(add(msm, 0x500), 0x0), 0x000000000000000000000000000000000e3e981d60c252e2ae55aea1fe0fa41e)
            mstore(add(add(msm, 0x500), 0x20), 0x8f3140196cbe29b1592a6ad6037f14a423eb88a7fa4f80fd370e7d2f2d2fe0eb)
            mstore(add(add(msm, 0x500), 0x40), 0x0000000000000000000000000000000018b3adb08900b26647bc374f4e14bc76)
            mstore(add(add(msm, 0x500), 0x60), 0xe6717a6dc6066212e09041a6f0a164c951a01959f1a77a8657114377c2b604ad)
            mstore(add(add(msm, 0x5a0), 0x0), 0x0000000000000000000000000000000019f2959862321408dbf7626961096c00)
            mstore(add(add(msm, 0x5a0), 0x20), 0xe3dbb004fbee4e91734c8b490fad6a7ce371302935584229c2e968c684b36ce7)
            mstore(add(add(msm, 0x5a0), 0x40), 0x00000000000000000000000000000000118bb1767285586afdb6f4c2f399d2f4)
            mstore(add(add(msm, 0x5a0), 0x60), 0x953dfc54aba457452cbeaea3017df73084da652f4fcfc0f5c29b1ca6c6d5aa45)
            mstore(add(add(msm, 0x640), 0x0), 0x000000000000000000000000000000000e5b56dcb60279ba48d36a180ea13f71)
            mstore(add(add(msm, 0x640), 0x20), 0xd26672e656851fc1f643a7cb7508829bade2f74dd3a0195e546b08fc6499dfca)
            mstore(add(add(msm, 0x640), 0x40), 0x0000000000000000000000000000000007e298ed9c7731a39586d5e39d6efb37)
            mstore(add(add(msm, 0x640), 0x60), 0xd7cecc18f9e2fe03cc5705133eab8d84870af0c603a6773e506793fa6f39c4a6)
            mstore(add(add(msm, 0x6e0), 0x0), 0x0000000000000000000000000000000012bc54d92f89bf4b893decbdc2b2ed72)
            mstore(add(add(msm, 0x6e0), 0x20), 0xe904609c31938d59c66f212816b2fafe0e7015a444a463f10fd00b468e36434d)
            mstore(add(add(msm, 0x6e0), 0x40), 0x000000000000000000000000000000000a9f21a80d2d662d377b822b5fb41d77)
            mstore(add(add(msm, 0x6e0), 0x60), 0x36940f01fa9edd86e01c983146f6b1936e5ae7948d98601e20ff439e2a6a2c4f)
            mstore(add(add(msm, 0x780), 0x0), 0x0000000000000000000000000000000013e10d4a60f623041ff43df2fc8e3836)
            mstore(add(add(msm, 0x780), 0x20), 0x917122cae9329cb7a37dbf6e5acd2be13c783663b6cdb5c65b151f506ab4fa35)
            mstore(add(add(msm, 0x780), 0x40), 0x0000000000000000000000000000000019e34089e6cbfd14c0d8b1ebbccb7a82)
            mstore(add(add(msm, 0x780), 0x60), 0x1f71ac3f6cfaeb153e9ebb88430935017e36728d4023921b929ce93415e369f6)
            mstore(add(add(msm, 0x820), 0x0), 0x0000000000000000000000000000000004827ae564958399a5f14c23af498fb9)
            mstore(add(add(msm, 0x820), 0x20), 0xa04eb2c8218151034c077c5a22b112ef451620a0bc2e80a453fd6198190bf01d)
            mstore(add(add(msm, 0x820), 0x40), 0x0000000000000000000000000000000016afc93dc1f912cbb1552f9398f0f007)
            mstore(add(add(msm, 0x820), 0x60), 0x72a19d1cb6db9544a2bd92c4c649e49f9a7fa103f5d098f54561f82f0b7f86b1)
            mstore(add(add(msm, 0x8c0), 0x0), 0x00000000000000000000000000000000094bb3e18e3ab2e56428aea9a36d267c)
            mstore(add(add(msm, 0x8c0), 0x20), 0x1c22653ee1382e8cad0f170b84c8aef295e296ad421c953e159696aaeb9057c3)
            mstore(add(add(msm, 0x8c0), 0x40), 0x000000000000000000000000000000000af4eb5ca91c1d8b7743fb8704083493)
            mstore(add(add(msm, 0x8c0), 0x60), 0x4970b07b4dfef02a71dc5799603ea476a6763efa9622cbf877b63e5ef585c54a)
            mstore(add(add(msm, 0x960), 0x0), 0x000000000000000000000000000000001636d1df73602d25cda4e03c0df06fc0)
            mstore(add(add(msm, 0x960), 0x20), 0x30aff39c0ade7d570575e369539ef8a255d81252a88163bcd0fee4be7dccfa14)
            mstore(add(add(msm, 0x960), 0x40), 0x000000000000000000000000000000000d607cb22e21845aecdafbcf6c264b5d)
            mstore(add(add(msm, 0x960), 0x60), 0x62946b926587b6d60e29263b43d31483b04e7b96338a1b2226394d4a7b79818e)
            mstore(add(add(msm, 0xa00), 0x0), 0x0000000000000000000000000000000014afe5da74b4d09d84ea826c246f9582)
            mstore(add(add(msm, 0xa00), 0x20), 0xbfd00e6d6aed9b7c8946c7e55a48fc8f40a047abe70135278505a70ff37d9e25)
            mstore(add(add(msm, 0xa00), 0x40), 0x000000000000000000000000000000000dbb3f0106d7af3b42910d10960bb810)
            mstore(add(add(msm, 0xa00), 0x60), 0x00bcdd023f4ace0bc6c937c2d9cb93f818bb4ccb323fb604d5a8b5b9b3632f60)
            mstore(add(add(msm, 0xaa0), 0x0), 0x000000000000000000000000000000000168b25b66ca67e047ae9fd6fc9bc0b3)
            mstore(add(add(msm, 0xaa0), 0x20), 0xae975e768b171bf6ba79f1264d24c855a95e7fab716951a652d85667a7cb528d)
            mstore(add(add(msm, 0xaa0), 0x40), 0x000000000000000000000000000000000fe1d77630f5a7a761167890cccfbdd0)
            mstore(add(add(msm, 0xaa0), 0x60), 0xe927f02956291294a3b8c963b319d4755d3bb94da8bcf259924bee4eca3c0008)
            for { let i := 0 } lt(i, N_PUBLIC) { i := add(i, 1) } {
                mstore(add(msm, add(mul(i, 160), 128)), calldataload(add(publicInputs.offset, mul(i, 32))))
            }
            let acc := add(msm, 2880)
            // L' = sum x_i * IC_(i+1)
            let s := staticcall(144504, 0x0c, msm, 2880, acc, 128)
            if or(iszero(s), iszero(eq(returndatasize(), 128))) { ok := 0 }
            if and(s, eq(returndatasize(), 128)) {
                // L = L' + IC0
                mstore(add(add(acc, 128), 0x0), 0x0000000000000000000000000000000013f622773f835eb528fff6740d365eb1)
                mstore(add(add(acc, 128), 0x20), 0x4bcd0d7c8657b6f46d8fc3bae53b00f7ddd4ee401ff8be6dd4bbec2706ad9581)
                mstore(add(add(acc, 128), 0x40), 0x00000000000000000000000000000000112bc099a2ee01442ccc95029cdfd4dd)
                mstore(add(add(acc, 128), 0x60), 0x4da637df21bb18827a9581588de1503fbf508e107554c2b210f4bceb3ea3b407)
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

