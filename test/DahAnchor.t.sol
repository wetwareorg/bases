// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import {Test} from "forge-std/Test.sol";
import {Bases} from "../src/Bases.sol";
import {ISP1Verifier} from "../src/ISP1Verifier.sol";

contract MockSP1Verifier is ISP1Verifier {
    bool public shouldPass = true;
    error MockProofInvalid();

    function setPass(bool pass) external {
        shouldPass = pass;
    }

    function verifyProof(bytes32, bytes calldata, bytes calldata proofBytes) external view override {
        if (!shouldPass || proofBytes.length == 0) revert MockProofInvalid();
    }
}

contract DahAnchorTest is Test {
    Bases internal bases;
    MockSP1Verifier internal verifier;

    // Golden 112-byte O(x) from wetwareorg/catalog vectors/dah-2/vectors.json
    bytes internal constant GOLDEN_OX =
        hex"000000020000000118e3b9b712bd8d90c353a413a57827c09080f24ab880b1d153a8644da8598801ceb1a9319466751727c3ec27a80a7c2f93f1d89c94c2097bc058640de5cd72f04a441742e099408526f30bc3ee9cd057996a066616b9936c72725db90f7720c20000000000000002";
    bytes32 internal constant GOLDEN_PREV = 0x18e3b9b712bd8d90c353a413a57827c09080f24ab880b1d153a8644da8598801;
    bytes32 internal constant GOLDEN_DELTA = 0xceb1a9319466751727c3ec27a80a7c2f93f1d89c94c2097bc058640de5cd72f0;
    bytes32 internal constant GOLDEN_NEXT = 0x4a441742e099408526f30bc3ee9cd057996a066616b9936c72725db90f7720c2;
    bytes32 internal constant GOLDEN_OX_SHA256 = 0x432fd071f70da21b6e2237843b2266da4a9abb5d4b0c0858898df0396622b236;
    bytes32 internal constant TEST_VKEY = 0xaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa;

    function setUp() public {
        bases = new Bases("https://helix.example/wiki/dna:");
        verifier = new MockSP1Verifier();
    }

    function test_anchorDah_goldenOxVector() public {
        assertEq(sha256(GOLDEN_OX), GOLDEN_OX_SHA256);

        bases.setCriticVerifier(verifier);
        bases.setCriticVKey(TEST_VKEY, true);

        vm.expectEmit(true, true, false, true);
        emit Bases.DahAnchored(TEST_VKEY, 1, GOLDEN_PREV, GOLDEN_DELTA, GOLDEN_NEXT, 2);

        bytes32 anchored = bases.anchorDah(TEST_VKEY, GOLDEN_OX, hex"deadbeef");
        assertEq(anchored, GOLDEN_NEXT);
        assertTrue(bases.anchoredDahRoots(GOLDEN_NEXT));
        assertEq(bases.latestDahRoot(), GOLDEN_NEXT);
        assertEq(bases.latestDahMaxRank(), 2);
    }

    function test_anchorDah_revertsWhenVerifierNotSet() public {
        vm.expectRevert(Bases.VerifierNotSet.selector);
        bases.anchorDah(TEST_VKEY, GOLDEN_OX, hex"deadbeef");
    }

    function test_anchorDah_revertsWhenVKeyNotAllowed() public {
        bases.setCriticVerifier(verifier);
        vm.expectRevert(abi.encodeWithSelector(Bases.InvalidCriticVKey.selector, TEST_VKEY));
        bases.anchorDah(TEST_VKEY, GOLDEN_OX, hex"deadbeef");
    }

    function test_anchorDah_revertsOnWrongVersionOrLength() public {
        bases.setCriticVerifier(verifier);
        bases.setCriticVKey(TEST_VKEY, true);

        vm.expectRevert(abi.encodeWithSelector(Bases.InvalidPublicValuesLength.selector, 4));
        bases.anchorDah(TEST_VKEY, hex"00000002", hex"deadbeef");

        bytes memory badVersion = GOLDEN_OX;
        badVersion[3] = 0x01;
        vm.expectRevert(abi.encodeWithSelector(Bases.InvalidDahVersion.selector, 1));
        bases.anchorDah(TEST_VKEY, badVersion, hex"deadbeef");
    }

    function test_anchorDah_revertsOnInvalidProof() public {
        bases.setCriticVerifier(verifier);
        bases.setCriticVKey(TEST_VKEY, true);
        verifier.setPass(false);

        vm.expectRevert(MockSP1Verifier.MockProofInvalid.selector);
        bases.anchorDah(TEST_VKEY, GOLDEN_OX, hex"deadbeef");
    }

    function test_onlyCriticAuthorityCanConfigure() public {
        vm.prank(address(0xBEEF));
        vm.expectRevert(abi.encodeWithSelector(Bases.UnauthorizedCriticAuthority.selector, address(0xBEEF)));
        bases.setCriticVerifier(verifier);

        vm.prank(address(0xBEEF));
        vm.expectRevert(abi.encodeWithSelector(Bases.UnauthorizedCriticAuthority.selector, address(0xBEEF)));
        bases.setCriticVKey(TEST_VKEY, true);
    }
}
