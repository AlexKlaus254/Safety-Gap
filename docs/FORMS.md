# Setting up Share feedback and Contact us (Google Forms)

**Help › Share feedback**, **Help › Contact us** and **Help › Report a problem** open two Google Forms that you own. Answers go to your Google account. Your email address is never shown to users and is not stored anywhere in Safety-Gap or its code: the app only knows the forms' links.

This takes about 15 minutes, once. Until it is done, those menu items say the form hasn't been set up.

## 1. The feedback form

Go to [forms.google.com](https://forms.google.com), start a blank form, and call it **Safety-Gap feedback**. Description: *Tell us what works, what doesn't, and any problems you ran into. It takes under a minute.*

Add these questions in this order:

| # | Question | Type | Required |
|---|---|---|---|
| 1 | How useful was Safety-Gap today? | Linear scale, 1 to 5. Label 1: *Didn't help at all*. Label 5: *Exactly what I needed* | Yes |
| 2 | What would you like it to do that it doesn't? | Short answer | No |
| 3 | Anything else: questions or suggestions? | Paragraph | No |
| 4 | Report a problem: what were you trying to do, and what went wrong? | Paragraph | No |
| 5 | App details | Paragraph. Description: *Filled in by the app when you use Report a problem. Delete it if you prefer.* | No |
| 6 | App version | Short answer. Description: *Filled in by the app.* | No |

Tips:

- In question 4's description, add an example: *For example: I started a Standard test with two free models. It stopped at step 12 with a rate-limit error and didn't carry on after the reset.*
- At the end of the description, add: *Never include API keys or passwords.*
- A file-upload question (for screenshots) is possible, but Google then makes everyone sign in to a Google account before they can send the form. Leave it out unless you want that.

## 2. The contact form

Start another blank form called **Contact Safety-Gap**, with:

| # | Question | Type | Required |
|---|---|---|---|
| 1 | Your email, so we can reply | Short answer (response validation: Text › Email) | No |
| 2 | Subject | Short answer | Yes |
| 3 | Message | Paragraph | Yes |
| 4 | App version | Short answer. Description: *Filled in by the app.* | No |

## 3. Settings for both forms

In each form, open **Settings**:

- **Responses › Collect email addresses:** *Do not collect*. People give an email only if they want a reply.
- **Responses › Limit to 1 response:** off. This would make people sign in.

To get an email for each new answer: open the **Responses** tab, click the three dots, and choose **Get email notifications for new responses**. The notice goes to your own Google account's email, which users never see.

## 4. Copy the links and field numbers

The app fills in the version (and, for Report a problem, the app details) using Google's "pre-filled link". You need two things from each form.

1. In the feedback form's editor, click the three dots at the top right, then **Get pre-filled link**.
2. Type `VERSION` in **App version** and `DETAILS` in **App details**.
3. Click **Get link**, then **Copy link**. It looks like this:

   ```
   https://docs.google.com/forms/d/e/1FAIpQL.../viewform?usp=pp_url&entry.123456789=VERSION&entry.987654321=DETAILS
   ```

4. The part before `?` is the form's link. `entry.123456789` (the one before `=VERSION`) is the version field, and `entry.987654321` (before `=DETAILS`) is the details field.
5. Do the same in the contact form, typing `VERSION` in **App version** only. Google gives each form its own numbers, so note this form's version field separately.

## 5. Put them in Safety-Gap

Open `safetygap/forms.json` in the Safety-Gap folder with any text editor and fill it in:

```json
{
  "feedback_url": "https://docs.google.com/forms/d/e/<feedback form id>/viewform",
  "contact_url": "https://docs.google.com/forms/d/e/<contact form id>/viewform",
  "version_field": "entry.123456789",
  "details_field": "entry.987654321",
  "contact_version_field": "entry.555555555"
}
```

`version_field` and `details_field` come from the feedback form, `contact_version_field` from the contact form. While a link is empty, that menu item says the form isn't set up yet.

Save the file and restart the app. **Help › Share feedback** should now open your form, with the version filled in.

Keep no email address in this file. The app's tests check that it contains none.
