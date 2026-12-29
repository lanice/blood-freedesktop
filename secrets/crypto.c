// OpenSSL 3 binding for the encrypted Secret Service transfer algorithm.
// The protocol specifies the legacy IETF group. Leave key generation,
// public-key validation, derivation, randomness and padding to the provider.
#include <stdbool.h>
#include <stdint.h>
#include <openssl/bn.h>
#include <openssl/core_names.h>
#include <openssl/dh.h>
#include <openssl/evp.h>
#include <openssl/kdf.h>
#include <openssl/param_build.h>
#include <openssl/rand.h>

typedef struct {
    EVP_PKEY *local;
    unsigned char key[16];
    bool ready;
} Exchange;

void bfs_free(Exchange *ctx) {
    if (ctx) {
        EVP_PKEY_free(ctx->local);
        OPENSSL_clear_free(ctx, sizeof *ctx);
    }
}

// Both the local parameters and peer public key use the fixed group.
static EVP_PKEY *parameters(const uint8_t *peer, int length) {
    EVP_PKEY *result = NULL;
    BIGNUM *p = BN_get_rfc2409_prime_1024(NULL), *g = BN_new();
    BIGNUM *pub = peer ? BN_bin2bn(peer, length, NULL) : NULL;
    OSSL_PARAM_BLD *builder = OSSL_PARAM_BLD_new();
    OSSL_PARAM *params = NULL;
    EVP_PKEY_CTX *import = EVP_PKEY_CTX_new_from_name(NULL, "DH", NULL);
    if (p && g && builder && import && BN_set_word(g, 2) &&
        OSSL_PARAM_BLD_push_BN(builder, OSSL_PKEY_PARAM_FFC_P, p) &&
        OSSL_PARAM_BLD_push_BN(builder, OSSL_PKEY_PARAM_FFC_G, g) &&
        (!peer || (pub && OSSL_PARAM_BLD_push_BN(builder, OSSL_PKEY_PARAM_PUB_KEY, pub))) &&
        (params = OSSL_PARAM_BLD_to_param(builder)) &&
        EVP_PKEY_fromdata_init(import) > 0) {
        int what = peer ? EVP_PKEY_PUBLIC_KEY : EVP_PKEY_KEY_PARAMETERS;
        if (EVP_PKEY_fromdata(import, &result, what, params) <= 0) {
            EVP_PKEY_free(result);
            result = NULL;
        }
    }
    EVP_PKEY_CTX_free(import);
    OSSL_PARAM_free(params);
    OSSL_PARAM_BLD_free(builder);
    BN_free(pub);
    BN_free(g);
    BN_free(p);
    return result;
}

Exchange *bfs_new(uint8_t *out, size_t size) {
    if (size != 128) return NULL;
    EVP_PKEY *params = parameters(NULL, 0);
    EVP_PKEY_CTX *gen = params ? EVP_PKEY_CTX_new_from_pkey(NULL, params, NULL) : NULL;
    Exchange *ctx = OPENSSL_zalloc(sizeof *ctx);
    BIGNUM *pub = NULL;
    if (!ctx || !gen || EVP_PKEY_keygen_init(gen) <= 0 ||
        EVP_PKEY_generate(gen, &ctx->local) <= 0 ||
        !EVP_PKEY_get_bn_param(ctx->local, OSSL_PKEY_PARAM_PUB_KEY, &pub) ||
        BN_bn2binpad(pub, out, 128) != 128) {
        bfs_free(ctx);
        ctx = NULL;
    }
    BN_free(pub);
    EVP_PKEY_CTX_free(gen);
    EVP_PKEY_free(params);
    return ctx;
}

bool bfs_accept(Exchange *ctx, const uint8_t *input, size_t size) {
    if (!size || size > 128 || !ctx->local) return false;
    EVP_PKEY *peer = parameters(input, (int)size);
    EVP_PKEY_CTX *check = peer ? EVP_PKEY_CTX_new_from_pkey(NULL, peer, NULL) : NULL;
    EVP_PKEY_CTX *dh = EVP_PKEY_CTX_new_from_pkey(NULL, ctx->local, NULL);
    EVP_KDF *hkdf = EVP_KDF_fetch(NULL, "HKDF", NULL);
    EVP_KDF_CTX *derive = hkdf ? EVP_KDF_CTX_new(hkdf) : NULL;
    unsigned char shared[128];
    size_t n = sizeof shared;
    OSSL_PARAM params[] = {
        OSSL_PARAM_construct_utf8_string(OSSL_KDF_PARAM_DIGEST, "SHA256", 0),
        OSSL_PARAM_construct_octet_string(OSSL_KDF_PARAM_KEY, shared, sizeof shared),
        OSSL_PARAM_construct_end()
    };
    ctx->ready = check && dh && derive && EVP_PKEY_public_check(check) == 1 &&
        EVP_PKEY_derive_init(dh) > 0 && EVP_PKEY_CTX_set_dh_pad(dh, 1) > 0 &&
        EVP_PKEY_derive_set_peer(dh, peer) > 0 &&
        EVP_PKEY_derive(dh, shared, &n) > 0 && n == sizeof shared &&
        EVP_KDF_derive(derive, ctx->key, sizeof ctx->key, params) == 1;
    OPENSSL_cleanse(shared, sizeof shared);
    EVP_KDF_CTX_free(derive);
    EVP_KDF_free(hkdf);
    EVP_PKEY_CTX_free(dh);
    EVP_PKEY_CTX_free(check);
    EVP_PKEY_free(peer);
    EVP_PKEY_free(ctx->local);
    ctx->local = NULL;
    return ctx->ready;
}

static int32_t transfer(Exchange *ctx, int encrypt, const uint8_t *iv,
                        const uint8_t *input, size_t size, uint8_t *out, size_t capacity) {
    if (!ctx->ready || size > 65552 || capacity < size + 16) return -1;
    EVP_CIPHER_CTX *cipher = EVP_CIPHER_CTX_new();
    int used = 0, last = 0;
    bool ok = cipher &&
        EVP_CipherInit_ex2(cipher, EVP_aes_128_cbc(), ctx->key, iv, encrypt, NULL) == 1 &&
        EVP_CipherUpdate(cipher, out, &used, input, (int)size) == 1 &&
        EVP_CipherFinal_ex(cipher, out + used, &last) == 1;
    EVP_CIPHER_CTX_free(cipher);
    if (!ok) OPENSSL_cleanse(out, capacity);
    return ok ? used + last : -1;
}

int32_t bfs_encrypt(Exchange *ctx, const uint8_t *input, size_t n,
                    uint8_t *iv, size_t iv_len, uint8_t *out, size_t cap) {
    if (iv_len != 16 || n > 65536 || RAND_bytes(iv, 16) != 1) return -1;
    return transfer(ctx, 1, iv, input, n, out, cap);
}

int32_t bfs_decrypt(Exchange *ctx, const uint8_t *iv, size_t iv_len,
                    const uint8_t *input, size_t n, uint8_t *out, size_t cap) {
    if (iv_len != 16 || !n || n % 16) return -1;
    return transfer(ctx, 0, iv, input, n, out, cap);
}
