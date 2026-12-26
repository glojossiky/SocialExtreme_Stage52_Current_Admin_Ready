# Mobile Release Checklist

- [ ] Production HTTPS API URL
- [ ] Android signing key stored outside source control
- [ ] iOS signing certificates/profiles configured
- [ ] Privacy policy and terms URLs
- [ ] Push notification credentials configured
- [ ] Deep-link domains verified
- [ ] Crash reporting configured
- [ ] Analytics consent/privacy controls reviewed
- [ ] Token refresh/revocation tested
- [ ] Account deletion/data export tested
- [ ] Media upload permissions tested
- [ ] Camera/microphone permissions tested
- [ ] Poor-network/offline behavior tested
- [ ] Store screenshots and metadata prepared
- [ ] Backend rate limits and monitoring enabled

## Stage 32 additions
- [ ] Configure real Android package/signing identity.
- [ ] Configure real iOS bundle identifier/signing team.
- [ ] Configure FCM/APNs provider and server credentials outside source control.
- [ ] Replace `socialextreme.example` with the production domain.
- [ ] Publish verified Android asset links and Apple association files.
- [ ] Confirm camera/microphone/photo privacy disclosures.
- [ ] Connect authenticated media upload to object storage/CDN.
- [ ] Enable production crash reporting and mobile analytics.
- [ ] Verify offline cache excludes credentials and private content.
- [ ] Test push/deep links on physical Android and iOS devices.
