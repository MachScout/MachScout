+++
title = "Why Is TCC on macOS So Weird? (And Why 27.3 Makes It Worse)"
date = 2026-11-29T12:00:00+02:00
draft = false
tags = ["macOS", "TCC", "security", "privacy"]
categories = ["macOS"]
description = "A short note on why granting TCC permissions on macOS is so painful for users and developers, and why Apple keeps it that way."
summary = "Why macOS makes you grant powerful permissions in System Settings, why there is no way to request them all at once, and what macOS 27.3 changes for AI agents."
toc = true
featuredImageAlt = "Cartoon titled Why Is macOS TCC So Weird? Permissions, privacy & macOS 27.3. A capybara in a detective hat hands folder, screen, and accessibility permission cards to a capybara guard in a booth with a padlock and a barrier, while a masked capybara behind a bush reaches for a ring of permission keys held by a friendly AI robot"
+++

## TL;DR

- On macOS, the most powerful permissions, such as Full Disk Access, Accessibility, and Screen Recording, can't be requested with a pop-up. The user has to find the app in System Settings and turn on each permission separately, usually with a password. There is no way to ask for all of them at once.
- I see three main reasons behind this: root can rewrite the authorization database, so the grant has to be a real user action in System Settings; Apple wants users to see and review which apps already have access; and AI agents that collect every permission become a way in for everyone else.
- macOS 27.3 makes it stricter still. Turning on Full Disk Access or the new System & App Protection Override now takes four steps and a separate confirmation for every capability.
- TCC bypasses are found all the time, so TCC protects you less from malware and more from apps that want more data than they need.
- If you build Mac apps and deploy them without MDM, permission onboarding is part of your product.

## Introduction

This is a short note about why TCC (Transparency, Consent, and Control) on macOS works the way it does, and why that makes life harder for both developers and users.

If you don't develop for the Mac: TCC is the macOS subsystem behind every "App would like to access…" prompt and every list in **System Settings › Privacy & Security**. A system daemon, `tccd`, keeps the user's decisions in `TCC.db` databases and checks them whenever an app touches the camera, your files, the screen, or other apps.

As a user, I like the idea behind TCC: apps should get only the permissions they actually need.

As a developer, I hate how it works. If my app needs several permissions, installing it becomes a lot more complicated.

## The problem

Today, to give an app a powerful permission such as Full Disk Access or Accessibility, the user has to open the right pane in System Settings, enable the permission for that specific app, and enter their password.

{{< image src="fda-grant-before-27-3.webp" alt="Screen recording: in System Settings the user opens Privacy & Security, then Full Disk Access, turns on the switch next to Terminal, enters the administrator password in the Privacy & Security is trying to modify your system settings prompt, and the switch stays on" caption="Granting Full Disk Access before macOS 27.3: open the right pane, flip the switch, enter your password." >}}

Not every permission works like this. Camera, microphone, contacts, calendars, and access to Desktop, Documents, and Downloads are still requested with a simple pop-up. The most powerful permissions are different.

On top of that, an app can't request several of these permissions in one flow: the user goes through System Settings once for every permission. And macOS 27.3 adds a new UI for Full Disk Access and Accessibility that makes granting these permissions even more involved.

I see several reasons behind this.

### 1. The authorization database

macOS is a "rootless" system: since System Integrity Protection, even root can't do everything. The catch is that the admin password prompt in System Settings is not protected the same way. Which operations require a password, and whose password, is decided by the [authorization database](https://scriptingosx.com/2018/05/demystifying-root-on-macos-part-4-the-authorization-database/) (`/var/db/auth.db`), and root can rewrite its rules. For example, this command removes the password prompt from the Date & Time settings:

```bash
sudo security authorizationdb write system.preferences.datetime allow
```

So if granting a TCC permission were only a matter of passing an authorization check, an attacker with root privileges could change the auth db so that the request to modify TCC.db is approved automatically, and then collect every permission they want.

{{< image src="authorization-database.webp" class="media-figure--bare" maxWidth="36rem" alt="A hand turns on a privacy setting while a screwdriver changes a separate authorization rule; a blue permission key flows from Settings into the TCC database, with a plug-in symbol on the rule card" caption="Changing an authorization rule can remove its password check, but it does not grant TCC access by itself. That still requires a deliberate action in System Settings." >}}

That's why Apple took this step: it closed the hole, but made life harder for users and developers. The grant has to come from a real user action inside System Settings, not from a prompt that anyone with root can answer.

### 2. Keeping granted permissions under control

Apple wants users to know which permissions their apps have. That's why, when you grant a permission to a new app, you also see every other app that already has it, and you can revoke it from the ones you no longer trust.

{{< image src="permission-review.webp" class="media-figure--bare" maxWidth="36rem" alt="A capybara reviews app permissions, removes an access key from a suspicious app, and sees a calendar reminder to review old access" caption="Permission lists and reminders help users review access and revoke it when they stop trusting an app." >}}

Newer versions of macOS go further and remind you about permissions you granted a long time ago. Since macOS 15 Sequoia, apps that capture the screen without the system window picker trigger a [monthly reminder](https://9to5mac.com/2024/08/14/macos-sequoia-screen-recording-prompt-monthly/) that asks whether the app should keep access. macOS also shows a notification with how many times an app has accessed your screen and system audio in the past 30 days, which is another strong nudge to revoke a permission you no longer need.
<!-- TODO(source): add the macOS version that introduced the 30-day screen access notification. -->

{{< image src="sequoia-reminder.png" maxWidth="20rem" alt="macOS dialog: “App” is requesting to bypass the system private window picker and directly access your screen and audio. This will allow “App” to record your screen and system audio, including personal or sensitive information that may be visible or audible. Buttons: Allow For One Month, Open System Settings." caption="The monthly screen recording reminder: Allow For One Month or Open System Settings. The app name is replaced." >}}

{{< image src="screen-access-notification.png" maxWidth="30rem" alt="macOS notification: App Is Accessing Your Screen. App has accessed your screen and system audio 3 times in the past 30 days. You can manage this in Settings." caption="A reminder about screen recording access, with a usage count for the past 30 days. The app name and icon are replaced." >}}

### 3. AI agents and their vulnerabilities

Many AI agents, such as Meta's Muse, ask for every permission they can get, often without a real need for all of them.

{{< image src="ai-agent-keys.webp" class="media-figure--bare" maxWidth="36rem" alt="A happy capybara user at a laptop offers a ring of folder, microphone, and drive keys to a friendly AI robot asking with open hands; a bandana-wearing capybara only peeks from behind a bush." caption="A user considers an AI agent's request for access while an attacker watches from the bushes." >}}

[Patrick Wardle](https://x.com/patrickwardle) (from [Objective-See](https://objective-see.org)) has shown how dangerous that is. In September 2026, he found a hole in Muse that let any other program on the Mac quietly take control of it, without any special privileges. As his [proof of concept](https://github.com/pwardle/not-a-mused) puts it, "Muse's access can potentially become the attacker's access." In other words, malware that TCC would stop on its own can borrow the permissions the user already granted to the agent.

It doesn't stop at the Mac. Once Muse on a Mac is compromised, the attacker can also task the user's other devices running Muse, including the iPhone app: get its location, scan for nearby Bluetooth devices, control HomeKit accessories, and search contacts, calendars, and reminders.

{{< tweet id="2102133359455424709" >}}

Apple noticed. In an [October 2 developer notice](https://developer.apple.com/news/?id=p6zjojqw), it warned that the risk of broad Full Disk Access grows as AI agents become more capable and autonomous, and promised additional controls. These arrived on November 16, 2026, in [macOS 27.3 beta 2](https://developer.apple.com/news/?id=oqng0zjk), and they are the reason the onboarding gets even longer.

## What changes in macOS 27.3

{{< image src="macos-27-3-onboarding.webp" class="media-figure--bare" alt="Cartoon of a capybara in a detective hat going through a roped-off course: find the app, flip the permission switches, unlock each padlock one by one, confirm with Touch ID, and finally reach an exhausted capybara holding a Permission granted dialog under a finish banner" >}}

Here is what macOS 27.3 beta 2 changes:

- **Device Control and Data Access** is split into two settings: **System & App Protection Override** and **Accessibility**.
- Before granting access, the user sees what the app could do with that access and has to confirm each capability separately.
- Users are encouraged to grant access only to the specific apps (for System & App Protection Override) or folders (for Full Disk Access) their workflow needs.
- Apps can be configured to ask every time they need access.
- A menu bar indicator appears while an app controls another app through System & App Protection Override.
- Permissions granted before macOS 27.3 stay in effect. Backup apps and assistive technologies can request entitlements to keep the old onboarding experience.

Here is what turning on Full Disk Access for Terminal looks like in macOS 27.3 beta 2. Flipping the switch no longer just asks for a password. First, macOS suggests choosing specific folders instead. If you insist on **Bypass System Protections**, a second sheet lists what the app will be able to do, with real numbers from your Mac: how many messages, emails, and photos it could read, plus thumbnails of those photos and the apps whose data it could reach. Every item is locked, and **Turn On Full Disk Access** becomes available only after you unlock each one separately. Only then comes the familiar Touch ID or password prompt.

{{< carousel label="Granting Full Disk Access in macOS 27.3 beta 2" caption="Full Disk Access in macOS 27.3 beta 2: four steps where there used to be one switch and a password." >}}
  {{< carousel-image src="fda-choose-folders.webp" alt="Sheet titled Choose Folders for Terminal.app to Access Instead of Full Disk Access, with Bypass System Protections, Cancel, and Choose Folders buttons" caption="Step 1: macOS suggests choosing specific folders instead." >}}
  {{< carousel-image src="fda-review-locked.webp" alt="Sheet saying Your Mac will not be able to protect your data from Terminal.app, listing locked items: read, change, delete, and export all data; view hidden and recently deleted photos; view history and browse as you" caption="Step 2: every capability is locked and has to be confirmed separately." >}}
  {{< carousel-image src="fda-review-unlocked.webp" alt="The same sheet with every item unlocked and the Turn On Full Disk Access button enabled" caption="Step 3: only after all items are unlocked can you turn on Full Disk Access." >}}
  {{< carousel-image src="fda-touch-id.webp" alt="Touch ID prompt asking to allow Terminal.app to bypass system protections for all folders and data, because Privacy & Security is trying to modify system settings" caption="Step 4: and finally, Touch ID or your password." >}}
{{< /carousel >}}

The new **System & App Protection Override** pane works the same way. Notice who is already waiting in the list: ChatGPT and Claude. The suggested alternative is to choose specific apps the requester may control. The review sheet adds two more items: **Control Your Mac, Apps, and Settings** and **Read and Monitor Everything**, which warns that the app can see everything you type, including passwords.

Granting the override is not the end of it. In the same pane, you pick which apps the requester may control, and for each of them you choose whether it can do so **At Any Time** or has to **Ask First**.

{{< carousel label="Granting System & App Protection Override in macOS 27.3 beta 2" caption="System & App Protection Override in macOS 27.3 beta 2: three steps to allow it, then a choice for every app it may control." >}}
  {{< carousel-image src="override-choose-apps.webp" alt="System & App Protection Override pane listing Autodesk Fusion, ChatGPT, and Claude as Not Allowed, with a sheet titled Choose Apps for zoom.us.app to Control" caption="Step 1: macOS suggests choosing specific apps to control instead." >}}
  {{< carousel-image src="override-review-locked.webp" alt="Sheet saying Your Mac will not be able to protect your data from zoom.us.app, with five locked items including Control Your Mac, Apps, and Settings and Read and Monitor Everything" caption="Step 2: five capabilities to confirm one by one." >}}
  {{< carousel-image src="override-review-unlocked.webp" alt="The same sheet with all five items unlocked and the Allow System & App Protection Override button enabled" caption="Step 3: all items unlocked, the override can be allowed." >}}
  {{< carousel-image src="override-app-list.webp" alt="System & App Protection Override pane with a Claude.app sheet: Choose when this app can control each app that appears here as you would. UTM.app is listed with Ask First selected" caption="Step 4: each app the requester may control is listed separately." >}}
  {{< carousel-image src="override-ask-first.webp" alt="Pop-up menu next to UTM.app with two options: Ask First, which is selected, and At Any Time" caption="Step 5: Ask First or At Any Time, per app." >}}
{{< /carousel >}}

The goal is that users grant these permissions consciously. The price is that every app needing them gets an even longer onboarding.

## Why can't an app request all permissions at once?

Why can't a Mac app ask for everything it needs in one flow? Because there is no API for that. Each of these permissions is a separate switch in System Settings, and each switch is a separate change that the user has to make and confirm. To see why nothing finer can be built around it, we need one more piece of the authorization database: authorization plugins.

An authorization plugin is a bundle in `/Library/Security/SecurityAgentPlugins` that adds its own mechanism to rules in the authorization database. When `authd` evaluates such a rule, it runs the plugin, and the plugin can show its own UI and decide whether to allow the operation. This is how privilege elevation products work: they let standard users perform selected admin tasks, such as installing apps or changing certain settings, without knowing an admin password.

The problem is what the plugin gets to see. When the user changes a permission such as Full Disk Access or Accessibility, the plugin has no way to tell which app the change is for. It can't even target a dedicated rule, because these permissions don't have one. Turning on the switch runs the same general rules every time:

- `system.preferences`
- `system.preferences.security`
- `com.apple.DiskManagement.reserveKEK`
- `system.services.directory.configure`

Some permissions do have rules of their own, so a plugin can at least tell which kind of permission is being changed, but not for which app. A privilege elevation product can't allow "Screen Recording for Zoom" and nothing else. Once the user may change privacy settings, they can add any app to any list.

So if you build a security product like this, you have to monitor changes after the permissions have already been granted. To make that easier, macOS 15.4 added [TCC modification events to Endpoint Security](https://mjtsai.com/blog/2025/03/28/macos-15-4-adds-tcc-events-to-endpoint-security) (`ES_EVENT_TYPE_NOTIFY_TCC_MODIFY`). Security products can observe TCC changes as they happen and react, for example by revoking an unexpected grant. But they still can't approve one specific change in advance. Note that an Endpoint Security client itself [must have Full Disk Access](https://developer.apple.com/documentation/endpointsecurity/es_new_client(_:_:)).

The one way to grant specific permissions to specific apps selectively is MDM: administrators can pre-approve them with a privacy preferences (PPPC) profile, and users never see the System Settings flow. Accessibility is the exception. In macOS 26.2, Apple [deprecated the Accessibility key](https://github.com/apple/device-management/blob/f878dea98f/mdm/profiles/com.apple.TCC.configuration-profile-policy.yaml#L155-L160) in these profiles and said it would stop working in macOS 27.0. In the end, macOS 27 [kept the key but softened it](https://developer.apple.com/documentation/devicemanagement/privacypreferencespolicycontrol/services-data.dictionary): the user gets a notification for each app and can change the setting in System Settings, so MDM can no longer set up Accessibility on its own.

## Security and vulnerabilities

If you follow Apple CVEs or security researchers even a little, you've probably noticed that TCC bypasses are found all the time, and they are relatively cheap. Even Apple values them less and less: according to Csaba Fitzl, the Apple Security Bounty [cut the reward](https://9to5mac.com/2025/12/02/apple-security-bounties-slashed-as-mac-malware-grows/) for a full TCC bypass from $30,500 to $5,000, and for a single TCC category from $5,000–10,000 to $1,000.

How often they turn up is easy to see from Csaba's own feed. In January 2025, he kept a running count of the macOS vulnerabilities he found: between January 14 and 17 alone there were three TCC bypasses and a SIP bypass, bringing the year's total to five.

{{< tweet ids="1879142052052840578 1879307155838582830 1879650425198309379 1880280080074829884" >}}
<!-- TODO(source): add a link if you have data on black-market prices for TCC bypasses. -->

You might think that, in that case, TCC makes no sense at all. But it protects primarily not against malware, but against unscrupulous developers who want to collect more data than they actually need.

Malware will always find a way around any protection. The only question is the price.

Apple keeps raising that price. In macOS 27, the user's `TCC.db` [moved](https://x.com/theevilbit/status/2066443202479976461) from `~/Library/Application Support/com.apple.TCC/` to a protected system container under `/private/var/containers/Data/ProtectedSystem/`. Even an app with Full Disk Access can no longer read or change it there, which should make TCC much harder to tamper with.

## What this means for developers

If your app is deployed through MDM, administrators can pre-approve most of these permissions with a PPPC profile (except Accessibility since macOS 27), and users never see this flow. If you ship directly to users, everything is on them, and onboarding is part of your product. A few things that help:

- **Open the exact pane.** Instead of "go to System Settings", open the right page with a URL such as `x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles` (Full Disk Access) or `?Privacy_Accessibility`. These URLs are not documented and occasionally change between releases, so test them on every new macOS version.
- **Check whether access was granted, and react when it is.** For Accessibility, use [`AXIsProcessTrustedWithOptions`](https://developer.apple.com/documentation/applicationservices/1459186-axisprocesstrustedwithoptions). For Screen Recording, use [`CGPreflightScreenCaptureAccess`](https://developer.apple.com/documentation/coregraphics/cgpreflightscreencaptureaccess()). There is no public API for Full Disk Access, so apps usually try to read a file that only FDA can open and treat failure as "not granted".
- **Show the user what to do.** A short animation or screenshot of the pane with your app highlighted saves more support tickets than any text.
- **Ask for less.** Each permission you drop removes a step from onboarding. If your app only needs a few folders, macOS 27.3 now lets the user grant exactly those, so your app must work correctly when it sees only part of the disk.
- **Plan for macOS 27.3.** Apps can no longer simply add themselves to the list: the user picks the app from a list, reviews what it will be able to do, and may choose to be asked every time. Backup apps and assistive technologies can [request entitlements](https://developer.apple.com/news/?id=oqng0zjk) to keep the old experience. Prepare for it now even if Apple doesn't ship it in 27.3 after all and moves it to a later release: it's a beta, but the direction is clear.

## Conclusion

Apple has done a lot of good work here. TCC gives users real control over what their apps can see and do, shows them who already has access, and keeps getting harder to bypass. That is genuinely useful, especially now that AI agents ask for everything at once.

The same protections also make the Mac harder to use. Users have to click through more screens to set up the apps they rely on, and developers have to spend real effort on onboarding just to get the access their apps need. Both sides pay for the security, and it is worth keeping that cost in mind when building for macOS.
