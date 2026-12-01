// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/// @title ISP1Verifier
/// @notice External SP1 BN254 Groth16 verifier interface. Never inline verifier bytecode in Bases.
interface ISP1Verifier {
    /// @notice Verifies a Groth16 proof for `programVKey` over `publicValues`. Reverts if invalid.
    function verifyProof(bytes32 programVKey, bytes calldata publicValues, bytes calldata proofBytes) external view;
}
