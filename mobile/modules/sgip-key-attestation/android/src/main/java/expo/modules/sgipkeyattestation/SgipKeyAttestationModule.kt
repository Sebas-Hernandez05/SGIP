package expo.modules.sgipkeyattestation

import android.os.Build
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition
import java.nio.charset.StandardCharsets
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.PrivateKey
import java.security.Signature
import java.security.spec.ECGenParameterSpec

class SgipKeyAttestationModule : Module() {
  private val keyAlias = "sgip_d15_hw_key"

  override fun definition() = ModuleDefinition {
    Name("SgipKeyAttestation")

    Function("hasHardwareKey") {
      val ks = KeyStore.getInstance("AndroidKeyStore")
      ks.load(null)
      ks.containsAlias(keyAlias)
    }

    Function("deleteHardwareKey") {
      val ks = KeyStore.getInstance("AndroidKeyStore")
      ks.load(null)
      if (ks.containsAlias(keyAlias)) {
        ks.deleteEntry(keyAlias)
      }
      true
    }

    Function("generateAttestedKey") { challenge: String ->
      val ks = KeyStore.getInstance("AndroidKeyStore")
      ks.load(null)
      if (ks.containsAlias(keyAlias)) {
        ks.deleteEntry(keyAlias)
      }
      val challengeBytes = challenge.toByteArray(StandardCharsets.UTF_8)
      try {
        generateKey(challengeBytes, true)
      } catch (_: Exception) {
        generateKey(challengeBytes, false)
      }
      val chain = ks.getCertificateChain(keyAlias)
        ?: throw IllegalStateException("No certificate chain generated")
      chain.map { Base64.encodeToString(it.encoded, Base64.NO_WRAP) }
    }

    Function("signPop") { message: String ->
      val ks = KeyStore.getInstance("AndroidKeyStore")
      ks.load(null)
      val priv = ks.getKey(keyAlias, null) as? PrivateKey
        ?: throw IllegalStateException("Hardware key not found")
      val sig = Signature.getInstance("SHA256withECDSA")
      sig.initSign(priv)
      sig.update(message.toByteArray(StandardCharsets.UTF_8))
      Base64.encodeToString(sig.sign(), Base64.NO_WRAP)
    }
  }

  private fun generateKey(challenge: ByteArray, strongBox: Boolean) {
    val kpg = KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore")
    val builder = KeyGenParameterSpec.Builder(
      keyAlias,
      KeyProperties.PURPOSE_SIGN or KeyProperties.PURPOSE_VERIFY
    )
      .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))
      .setDigests(KeyProperties.DIGEST_SHA256)
      .setAttestationChallenge(challenge)
    if (strongBox && Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
      builder.setIsStrongBoxBacked(true)
    }
    kpg.initialize(builder.build())
    kpg.generateKeyPair()
  }
}
