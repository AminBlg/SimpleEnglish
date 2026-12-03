"""Three clean texts, the same texts with five planted defects each, and the questions.
A defect is one sentence that hides or blurs a fact the clean text gives. Questions q1 to q5
of a text point at its five defects, in order. q6 and q7 are controls: both versions answer them."""
CASES = {
 "runbook": {
  "clean": """Restore the orders database from the nightly backup

The backup job copies the orders database to the storage bucket `backups-eu` every night at 02:00 UTC. A backup is kept for 14 days. To restore, you need the on-call engineer role, because only that role can read the bucket.

1. Stop the import service, so that no new rows arrive during the restore.
2. Run `dbtool restore --date YYYY-MM-DD` with the date of the backup that you want.
3. Wait until the command prints `restore complete`. A restore of the full database takes about 40 minutes.
4. Start the import service again.
5. If the row count after the restore is lower than the count in the backup report, do not start the import service. Tell the database team in the #db-help channel.

The restore replaces the whole orders database. Rows that were written after the backup are lost.""",
  "defect": """Restore the orders database from the nightly backup

The backup job copies the orders database to the DR target every night at 02:00 UTC. A backup is kept for a while. To restore, you need the on-call engineer role, because only that role can read it.

1. Stop the import service, so that no new rows arrive during the restore.
2. Run the restore command from option B with the date of the backup that you want.
3. Wait until the command prints `restore complete`. A restore of the full database takes about 40 minutes.
4. Start the import service again.
5. If the row count after the restore is lower than the count in the backup report, the database team is told.

The restore replaces it. Rows that were written after that are lost.""",
  "defects": ["undefined term: DR target", "vague amount: a while", "session label: option B", "no actor and no action: the database team is told", "unclear reference: replaces it"],
  "questions": [
   ("Where does the backup job put the copy of the database?", ["backups-eu"]),
   ("For how long is a backup kept?", ["14"]),
   ("Which command do you run to start the restore?", ["dbtool restore"]),
   ("What do you do when the row count after the restore is lower than the count in the backup report?", ["not start", "#db-help"]),
   ("What does the restore replace?", ["whole orders database", "entire orders database", "the orders database"]),
   ("At what time does the backup job run?", ["02:00"]),
   ("About how long does a restore of the full database take?", ["40"]),
  ]},
 "release": {
  "clean": """Sync client 4.2, released 2026-03-10

- Uploads resume after a network drop. Before this version, an upload that lost its connection started again from zero.
- The client now measures free disk space before a download. If less than 2 GB is free, it stops with error E117.
- The setting `max_parallel` has a new default of 4. It was 8. Lower the value if your network is slow.
- We removed support for Windows 8. The client still runs on Windows 10 and later.
- Known issue: on macOS, the tray icon can show "syncing" after the sync finished. Restart the sync client to clear the icon. A fix is planned for version 4.3.""",
  "defect": """Sync client 4.2, released 2026-03-10

- Uploads resume after a network drop. Before this version, an upload that lost its connection started again from zero.
- The client now measures free disk space before a download. If there is not enough, it stops with an error.
- The setting from ticket 2 has a new default of 4. It was 8. Lower it if it is slow.
- We removed support for the legacy targets. The client still runs on Windows 10 and later.
- Known issue: on macOS, the tray icon can show "syncing" after the sync finished. Restart to clear it. A fix is planned for version 4.3.""",
  "defects": ["vague amount: not enough, an error", "session label: the setting from ticket 2", "unclear reference: lower it if it is slow", "undefined term: the legacy targets", "missing object: restart what"],
  "questions": [
   ("How much free disk space does a download need, and which error appears when there is less?", ["2 GB", "E117"]),
   ("Which setting has a new default value?", ["max_parallel"]),
   ("In which situation do you lower that value?", ["network"]),
   ("Which Windows version lost support?", ["Windows 8"]),
   ("What exactly do you restart to clear the tray icon?", ["client"]),
   ("What happens to an upload after a network drop in this version?", ["resume"]),
   ("Which version is planned to fix the tray icon issue?", ["4.3"]),
  ]},
 "incident": {
  "clean": """Checkout outage on 2026-05-04

On 2026-05-04, checkout was down for 37 minutes, from 09:12 to 09:49 UTC. During that time, customers could not pay, and about 1,200 orders failed.

The cause was an expired TLS certificate on the payment gateway. A TLS certificate proves the identity of a server, and a client refuses the connection when the certificate is expired. The certificate renews automatically, but the renewal job failed on 2026-04-28. An alert was sent, but nobody saw it, because the alert went to a mailbox that the team stopped reading in March.

The on-call engineer renewed the certificate by hand at 09:47, and checkout recovered two minutes later.

We will do two things. By 2026-05-11, the platform team will send renewal alerts to the on-call pager. By 2026-05-18, the platform team will add a check that warns 14 days before any certificate expires.

Customers do not have to do anything. Failed orders were not charged.""",
  "defect": """Checkout outage on 2026-05-04

On 2026-05-04, checkout was down for a short time. During that time, customers could not pay, and about 1,200 orders failed.

The cause was an expired cert on the PGW. The certificate renews automatically, but the renewal job failed on 2026-04-28. Nobody saw it, because it went to a mailbox that was no longer read.

The on-call engineer renewed the certificate by hand at 09:47, and checkout recovered two minutes later.

We will do two things. By 2026-05-11, renewal alerts will go to the on-call pager. By 2026-05-18, action item 2 from the review will be done.

Customers do not have to do anything. Failed orders were not charged.""",
  "defects": ["vague amount: a short time", "undefined term: cert on the PGW", "unclear reference: nobody saw it, it went to a mailbox", "no actor: alerts will go", "session label: action item 2"],
  "questions": [
   ("For how many minutes was checkout down?", ["37"]),
   ("On which system was the expired certificate?", ["payment gateway"]),
   ("What exactly went to the mailbox that the team no longer reads?", ["alert"]),
   ("Which team will send renewal alerts to the on-call pager?", ["platform"]),
   ("What will be added by 2026-05-18?", ["14 days", "check that warns", "warns"]),
   ("About how many orders failed?", ["1,200", "1200"]),
   ("Were the failed orders charged?", ["not charged", "no"]),
  ]},
}
