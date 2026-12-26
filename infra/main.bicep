// Azure setup for ClaimSurge. Everything lives in one resource group.
// Started from Microsoft's azd template; see core/host/NOTICE.md.
targetScope = 'subscription'

@minLength(1)
@maxLength(64)
@description('Name of the azd environment. Used to give resources unique names.')
param environmentName string

@minLength(1)
@description('Azure region. The project uses West US 3.')
param location string

@description('Resource group that holds everything for this project.')
param resourceGroupName string = 'rg-claimsurge'

@description('Email address that receives the budget alerts.')
param budgetAlertEmail string

@description('Monthly budget for the resource group, in US dollars. It warns; it does not stop spending.')
param budgetAmount int = 50

@description('First day of a month, as yyyy-MM-01. Set once by the hook in azure.yaml.')
// The empty default matters: without it azd asks for the value before the hook has run.
param budgetStartDate string = ''

@description('Your own account, which gets access to call the model and to the data. azd fills this in.')
param principalId string

@description('User when a person runs azd, ServicePrincipal in a pipeline. azd fills this in.')
param principalType string = 'User'

@description('Model deployed in the Foundry project. It also reads the pictures (chosen in task 3a).')
param modelName string = 'gpt-6-luna'
param modelVersion string = '2026-09-22'

@description('Model rate limit, in thousands of tokens per minute.')
param modelCapacity int = 50

@description('Other model deployments. For the image model, capacity is requests a minute.')
param extraModels array = [
  // Makes the made-up pictures (tasks 3a and 6).
  { name: 'gpt-image-2.5-sunburst', version: '2026-09-08', capacity: 2 }
]

var tags = {
  'azd-env-name': environmentName
}
var resourceToken = toLower(uniqueString(subscription().id, environmentName, location))

resource rg 'Microsoft.Resources/resourceGroups@2021-04-01' = {
  name: resourceGroupName
  location: location
  tags: tags
}

module foundry './core/ai/foundry.bicep' = {
  name: 'foundry'
  scope: rg
  params: {
    name: 'aif-claimsurge-${resourceToken}'
    projectName: 'claimsurge'
    location: location
    tags: tags
    modelName: modelName
    modelVersion: modelVersion
    modelCapacity: modelCapacity
    extraModels: extraModels
  }
}

// The stand-in claims system and the working store.
module database './core/data/cosmos.bicep' = {
  name: 'cosmos'
  scope: rg
  params: {
    name: 'cosmos-claimsurge-${resourceToken}'
    location: location
    tags: tags
  }
}

module appServicePlan './core/host/appserviceplan.bicep' = {
  name: 'appserviceplan'
  scope: rg
  params: {
    name: 'plan-claimsurge-${resourceToken}'
    location: location
    tags: tags
    sku: {
      name: 'B1'
    }
  }
}

module signInIdentity './core/security/signin-identity.bicep' = {
  name: 'signin-identity'
  scope: rg
  params: {
    name: 'id-claimsurge-signin-${resourceToken}'
    location: location
    tags: tags
  }
}

module web './core/host/appservice.bicep' = {
  name: 'web'
  scope: rg
  params: {
    name: 'app-claimsurge-${resourceToken}'
    location: location
    tags: union(tags, { 'azd-service-name': 'web' })
    appServicePlanId: appServicePlan.outputs.id
    signInIdentityId: signInIdentity.outputs.id
    runtimeName: 'python'
    runtimeVersion: '3.12'
    // Serves the API and the built screens. Microsoft Learn shows plain uvicorn for FastAPI on App Service.
    appCommandLine: 'python -m uvicorn app.main:app --host 0.0.0.0 --port 8000'
    scmDoBuildDuringDeployment: true
    // None of these is a secret.
    appSettings: {
      // Read by Microsoft Agent Framework.
      FOUNDRY_PROJECT_ENDPOINT: foundry.outputs.projectEndpoint
      FOUNDRY_MODEL: foundry.outputs.modelDeploymentName
      // Read by the connector. The app signs in to it with its own identity.
      COSMOS_ENDPOINT: database.outputs.endpoint
      // Read by App Service sign-in: the identity it uses instead of a client secret.
      OVERRIDE_USE_MI_FIC_ASSERTION_CLIENTID: signInIdentity.outputs.clientId
    }
  }
}

module signIn './core/security/signin.bicep' = {
  name: 'signin'
  scope: rg
  params: {
    webAppName: web.outputs.name
    appUniqueName: 'claimsurge-web-${resourceToken}'
    appDisplayName: 'ClaimSurge demo'
    signInIdentityPrincipalId: signInIdentity.outputs.principalId
    // The person running setup can open the page. A pipeline is not a person, so it gets no assignment.
    userIds: principalType == 'ServicePrincipal' ? [] : [principalId]
  }
}

module modelAccess './core/security/foundry-access.bicep' = {
  name: 'foundry-access'
  scope: rg
  params: {
    foundryName: foundry.outputs.name
    principals: [
      {
        id: web.outputs.identityPrincipalId
        type: 'ServicePrincipal'
      }
      {
        id: principalId
        type: empty(principalType) ? 'User' : principalType
      }
    ]
  }
}

module databaseAccess './core/security/cosmos-access.bicep' = {
  name: 'cosmos-access'
  scope: rg
  params: {
    accountName: database.outputs.name
    principalIds: [web.outputs.identityPrincipalId, principalId]
  }
}

module budget './core/cost/budget.bicep' = {
  name: 'budget'
  scope: rg
  params: {
    name: 'budget-claimsurge'
    amount: budgetAmount
    startDate: budgetStartDate
    contactEmail: budgetAlertEmail
  }
}

// azd saves these in .azure/, which is never committed. In a new copy of the repository, `azd env refresh` restores them.
output BUDGET_START_DATE string = budgetStartDate
output AZURE_LOCATION string = location
output AZURE_TENANT_ID string = tenant().tenantId
output AZURE_RESOURCE_GROUP string = rg.name
output FOUNDRY_ACCOUNT_NAME string = foundry.outputs.name
output FOUNDRY_PROJECT_ENDPOINT string = foundry.outputs.projectEndpoint
output FOUNDRY_MODEL string = foundry.outputs.modelDeploymentName
output COSMOS_ACCOUNT_NAME string = database.outputs.name
output COSMOS_ENDPOINT string = database.outputs.endpoint
output WEB_APP_NAME string = web.outputs.name
output WEB_APP_URL string = web.outputs.uri
output SIGN_IN_CLIENT_ID string = signIn.outputs.clientId
