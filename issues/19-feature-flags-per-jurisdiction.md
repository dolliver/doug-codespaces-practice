# Feature: turn features on or off per country

**Labels:** feature, international, platform
**Requested by:** PM, International Expansion

We want to launch Spain before every module is ready. For example:
- Trust accounting is off in Spain until legal signs off the client-money rules.
- E-invoicing is on in Spain only.
- The new deadline rules are in beta for Irish firms that opt in.

Today every feature is on for every firm. We need a way to enable a feature per
country, and override it per firm (beta customers), without a deploy.
A disabled feature should give a clear error in the API, not a 500.
Support needs to see which features a firm has.
