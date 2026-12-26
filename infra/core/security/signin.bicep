metadata description = 'Only invited people can open the web app: Microsoft Entra sign-in with assignment required, and no client secret.'
extension microsoftGraphV1

param webAppName string
@description('Name that identifies this app registration in the tenant, so that running setup again updates it.')
param appUniqueName string
@description('Name people see when they sign in.')
param appDisplayName string
@description('Principal (object) ID of the identity that stands in for a client secret.')
param signInIdentityPrincipalId string
@description('Object IDs of users assigned by setup. Invited people are assigned by scripts/invite-user.ps1.')
param userIds array

var issuer = '${environment().authentication.loginEndpoint}${tenant().tenantId}/v2.0'

resource web 'Microsoft.Web/sites@2024-11-01' existing = {
  name: webAppName
}

resource app 'Microsoft.Graph/applications@v1.0' = {
  uniqueName: appUniqueName
  displayName: appDisplayName
  signInAudience: 'AzureADMyOrg'
  api: {
    requestedAccessTokenVersion: 2
  }
  web: {
    redirectUris: ['https://${web.properties.defaultHostName}/.auth/login/aad/callback']
    implicitGrantSettings: {
      enableIdTokenIssuance: true
    }
  }

  // The web app proves who it is with its managed identity, so there is no client secret.
  resource identityInsteadOfSecret 'federatedIdentityCredentials@v1.0' = {
    name: '${app.uniqueName}/web-app-identity'
    issuer: issuer
    subject: signInIdentityPrincipalId
    audiences: ['api://AzureADTokenExchange']
  }
}

resource appPrincipal 'Microsoft.Graph/servicePrincipals@v1.0' = {
  appId: app.appId
  appRoleAssignmentRequired: true
}

resource microsoftGraph 'Microsoft.Graph/servicePrincipals@v1.0' existing = {
  appId: '00000003-0000-0000-c000-000000000000'
}

// With assignment required, people can't consent for themselves, so the person running setup consents for everyone.
resource consent 'Microsoft.Graph/oauth2PermissionGrants@v1.0' = {
  clientId: appPrincipal.id
  consentType: 'AllPrincipals'
  resourceId: microsoftGraph.id
  scope: 'openid profile email'
}

// The all-zero role is the default access role of an app that defines no roles of its own.
resource assignments 'Microsoft.Graph/appRoleAssignedTo@v1.0' = [
  for userId in userIds: {
    principalId: userId
    resourceId: appPrincipal.id
    appRoleId: '00000000-0000-0000-0000-000000000000'
  }
]

resource authSettings 'Microsoft.Web/sites/config@2024-11-01' = {
  parent: web
  name: 'authsettingsV2'
  properties: {
    platform: {
      enabled: true
      runtimeVersion: '~1'
    }
    globalValidation: {
      requireAuthentication: true
      unauthenticatedClientAction: 'RedirectToLoginPage'
    }
    identityProviders: {
      azureActiveDirectory: {
        enabled: true
        registration: {
          clientId: app.appId
          // Not a secret: the name of the app setting that holds the managed identity's client ID.
          clientSecretSettingName: 'OVERRIDE_USE_MI_FIC_ASSERTION_CLIENTID'
          openIdIssuer: issuer
        }
        validation: {
          defaultAuthorizationPolicy: {
            allowedApplications: [app.appId]
          }
        }
      }
    }
    login: {
      tokenStore: {
        enabled: true
      }
    }
  }
}

output clientId string = app.appId
