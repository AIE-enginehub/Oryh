# Connection protocol

The downloaded bootstrap is bound to the issuing server, such as
`https://oryh.ai/web/device`. Its helper calls POST <api_base_url>/auth/device/start
and polls the device token endpoint privately. Show only the verification
link and user code. Do not call the token endpoint through a model tool.

A successful sign-in resolves the user and company through `GET <api_base_url>/auth/me`
and fetches `GET <api_base_url>/my/skill-bundle`. The helper checks the downloaded manifest
before replacing the company directory. An HTML response or 405 Method Not Allowed
can mean the site root was used in place of the API address. Download the
bootstrap again from the correct site.
