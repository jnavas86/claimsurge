metadata description = 'Creates a Microsoft Foundry resource, one project, the main model deployment and any extra ones.'
param name string
param projectName string
param location string = resourceGroup().location
param tags object = {}
param modelName string
param modelVersion string
param modelCapacity int
param extraModels array = []

resource foundry 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: name
  location: location
  tags: tags
  kind: 'AIServices'
  sku: {
    name: 'S0'
  }
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    allowProjectManagement: true
    customSubDomainName: name
    publicNetworkAccess: 'Enabled'
    // Keys are turned off. Only Microsoft Entra sign-in can call the model.
    disableLocalAuth: true
  }
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: foundry
  name: projectName
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  properties: {}
}

resource model 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: foundry
  name: modelName
  sku: {
    name: 'GlobalStandard'
    capacity: modelCapacity
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: modelName
      version: modelVersion
    }
    versionUpgradeOption: 'OnceCurrentVersionExpired'
  }
  // Azure accepts one change to a Foundry resource at a time.
  dependsOn: [project]
}

@batchSize(1)
resource extra 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = [for item in extraModels: {
  parent: foundry
  name: item.name
  sku: {
    name: 'GlobalStandard'
    capacity: item.capacity
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: item.name
      version: item.version
    }
    versionUpgradeOption: 'OnceCurrentVersionExpired'
  }
  dependsOn: [model]
}]

output name string = foundry.name
output projectEndpoint string = 'https://${foundry.name}.services.ai.azure.com/api/projects/${project.name}'
output modelDeploymentName string = model.name
